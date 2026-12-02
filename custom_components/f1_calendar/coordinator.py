"""Data update coordinator for the F1 Race Calendar integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import F1ApiError, F1ScheduleClient, F1Session, parse_races
from .const import DOMAIN, STORAGE_VERSION, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)

type F1CalendarConfigEntry = ConfigEntry[F1CalendarCoordinator]


class F1CalendarCoordinator(DataUpdateCoordinator[list[F1Session]]):
    """Keep the schedule for last, this and next season up to date.

    The raw API data is cached on disk, so the calendar keeps working
    after a restart even when the API cannot be reached.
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
        self.last_fetched: str | None = None
        self.failed_seasons: list[int] = []

    async def _async_setup(self) -> None:
        """Load the cached schedule before the first refresh."""
        cached = await self.store.async_load()
        if cached:
            self.seasons = cached.get("seasons", {})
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

        # Drop seasons that are no longer relevant to keep the cache small.
        self.seasons = {
            key: value
            for key, value in self.seasons.items()
            if key.isdigit() and int(key) in wanted
        }

        if fetched_any:
            self.last_fetched = dt_util.utcnow().isoformat()
            await self.store.async_save(
                {"seasons": self.seasons, "last_fetched": self.last_fetched}
            )
        elif not self.seasons:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
            )
        else:
            _LOGGER.warning(
                "Could not reach the F1 schedule API, using the cached schedule "
                "from %s",
                self.last_fetched,
            )

        races = [race for key in sorted(self.seasons) for race in self.seasons[key]]
        return parse_races(races)
