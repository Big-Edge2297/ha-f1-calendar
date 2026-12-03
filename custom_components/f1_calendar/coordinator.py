"""Data update coordinator for the F1 Race Calendar integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    F1ApiError,
    F1ScheduleClient,
    F1Session,
    parse_openf1,
    parse_races,
    session_sort_key,
)
from .const import (
    CONF_SESSION_TYPES,
    DEFAULT_SESSION_TYPES,
    DOMAIN,
    STORAGE_VERSION,
    UPDATE_INTERVAL,
    SessionType,
)

_LOGGER = logging.getLogger(__name__)

# OpenF1 has no schedule data before this season.
OPENF1_FIRST_SEASON = 2023

type F1CalendarConfigEntry = ConfigEntry[F1CalendarCoordinator]


class F1CalendarCoordinator(DataUpdateCoordinator[list[F1Session]]):
    """Keep the schedule for last, this and next season up to date.

    Jolpica F1 is the main source. OpenF1 is asked only when it is needed:
    for testing days when the user picked them, and for any season that
    Jolpica has not published or could not deliver.

    The raw API data is cached on disk, so the calendar keeps working
    after a restart even when the APIs cannot be reached.
    """

    config_entry: F1CalendarConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: F1CalendarConfigEntry,
        client: F1ScheduleClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client
        self.store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self.seasons: dict[str, list[dict[str, Any]]] = {}
        self.openf1: dict[str, dict[str, list[dict[str, Any]]]] = {}
        self.last_fetched: str | None = None
        self.failed_seasons: list[int] = []
        self.failed_openf1: list[int] = []
        self.sources: dict[str, str] = {}

    @property
    def wants_testing(self) -> bool:
        """Return True when this calendar shows testing days."""
        selected = self.config_entry.options.get(
            CONF_SESSION_TYPES, DEFAULT_SESSION_TYPES
        )
        return SessionType.TESTING in selected

    async def _async_setup(self) -> None:
        """Load the cached schedule before the first refresh."""
        cached = await self.store.async_load()
        if cached:
            self.seasons = cached.get("seasons", {})
            self.openf1 = cached.get("openf1", {})
            self.last_fetched = cached.get("last_fetched")

    async def _async_update_data(self) -> list[F1Session]:
        """Fetch the schedule, falling back to the cache per season."""
        year = dt_util.now().year
        wanted = [year - 1, year, year + 1]
        # Last season never changes once it is over, so only fetch it when
        # it is not cached yet.
        to_fetch = [
            season
            for season in wanted
            if season != year - 1 or str(season) not in self.seasons
        ]

        fetched_any = False
        self.failed_seasons = []
        for season in to_fetch:
            try:
                races = await self.client.async_get_races(season)
            except F1ApiError as err:
                _LOGGER.debug("Could not refresh season %s: %s", season, err)
                self.failed_seasons.append(season)
                continue
            fetched_any = True
            if races:
                self.seasons[str(season)] = races
            elif str(season) not in self.seasons:
                # Next season is usually empty until the calendar is announced.
                _LOGGER.debug("No races published yet for %s", season)

        # OpenF1: testing days when wanted, and any season Jolpica lacks.
        self.failed_openf1 = []
        for season in self._openf1_seasons_to_fetch(wanted, year):
            try:
                data = await self.client.async_get_openf1(season)
            except F1ApiError as err:
                _LOGGER.debug("Could not refresh OpenF1 for %s: %s", season, err)
                self.failed_openf1.append(season)
                continue
            fetched_any = True
            if data["meetings"] and data["sessions"]:
                self.openf1[str(season)] = data

        # Drop seasons that are no longer relevant to keep the cache small.
        self.seasons = _only(self.seasons, wanted)
        self.openf1 = _only(self.openf1, wanted)

        if fetched_any:
            self.last_fetched = dt_util.utcnow().isoformat()
            await self.store.async_save(
                {
                    "seasons": self.seasons,
                    "openf1": self.openf1,
                    "last_fetched": self.last_fetched,
                }
            )
        elif not self.seasons and not self.openf1:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
            )
        else:
            _LOGGER.warning(
                "Could not reach the F1 schedule APIs, using the cached schedule "
                "from %s",
                self.last_fetched,
            )

        return self._build_sessions()

    def _openf1_seasons_to_fetch(self, wanted: list[int], year: int) -> list[int]:
        """Return the seasons OpenF1 needs to be asked about."""
        seasons: list[int] = []
        for season in wanted:
            key = str(season)
            if season < OPENF1_FIRST_SEASON:
                continue
            if key in self.seasons and not self.wants_testing:
                continue  # Jolpica has it all
            if season == year - 1 and key in self.openf1:
                continue  # last season is over, the cache is final
            seasons.append(season)
        return seasons

    def _build_sessions(self) -> list[F1Session]:
        """Merge both sources into one sorted list, Jolpica first."""
        sessions: list[F1Session] = []
        self.sources = {}
        for key in sorted(set(self.seasons) | set(self.openf1)):
            openf1 = self.openf1.get(key)
            from_openf1 = parse_openf1(**openf1) if openf1 else []
            if key in self.seasons:
                sessions.extend(parse_races(self.seasons[key]))
                testing = [
                    session
                    for session in from_openf1
                    if session.session_type is SessionType.TESTING
                ]
                sessions.extend(testing)
                self.sources[key] = (
                    "Jolpica F1 + OpenF1 testing" if testing else "Jolpica F1"
                )
            else:
                sessions.extend(from_openf1)
                self.sources[key] = "OpenF1"
        sessions.sort(key=session_sort_key)
        return sessions


def _only[T](cache: dict[str, T], wanted: list[int]) -> dict[str, T]:
    """Keep only the cached seasons that are still wanted."""
    return {
        key: value
        for key, value in cache.items()
        if key.isdigit() and int(key) in wanted
    }
