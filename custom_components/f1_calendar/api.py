"""Client and parser for the Jolpica F1 schedule API (the Ergast successor)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
import logging
import socket
from typing import Any

import aiohttp

from .const import (
    API_BASE_URL,
    API_SESSION_KEYS,
    API_TIMEOUT,
    RACE_SESSION_NAME,
    SESSION_DURATIONS,
    SessionType,
)

_LOGGER = logging.getLogger(__name__)


class F1ApiError(Exception):
    """Raised when the schedule could not be fetched or understood."""


@dataclass(frozen=True, slots=True)
class F1Session:
    """A single on-track session of a race weekend."""

    season: int
    round: int
    race_name: str
    session_type: SessionType
    session_name: str
    start: datetime | date
    circuit_name: str
    locality: str
    country: str
    url: str | None

    @property
    def all_day(self) -> bool:
        """Return True when only the date is known (time still to be confirmed)."""
        return not isinstance(self.start, datetime)

    @property
    def end(self) -> datetime | date:
        """Return the estimated end of the session."""
        if isinstance(self.start, datetime):
            return self.start + SESSION_DURATIONS[self.session_type]
        return self.start + timedelta(days=1)

    @property
    def uid(self) -> str:
        """Return an identifier that stays the same across refreshes."""
        slug = self.session_name.lower().replace(" ", "_")
        return f"f1-{self.season}-r{self.round:02d}-{slug}"

    @property
    def summary(self) -> str:
        """Return the calendar event title."""
        return f"{self.race_name} – {self.session_name}"

    @property
    def location(self) -> str:
        """Return a human readable location."""
        parts = [self.circuit_name, self.locality, self.country]
        return ", ".join(part for part in parts if part)

    @property
    def description(self) -> str:
        """Return the calendar event description."""
        lines = [
            f"Formula 1 {self.season} – Round {self.round}",
            f"{self.race_name}: {self.session_name}",
        ]
        if self.all_day:
            lines.append("Start time to be confirmed.")
        if self.url:
            lines.append(self.url)
        return "\n".join(lines)


def _parse_start(raw_date: str | None, raw_time: str | None) -> datetime | date | None:
    """Turn the API's separate date and UTC time strings into a start value."""
    if not raw_date:
        return None
    try:
        day = date.fromisoformat(raw_date)
    except ValueError:
        _LOGGER.debug("Ignoring session with invalid date %r", raw_date)
        return None
    if not raw_time:
        return day
    try:
        parsed = datetime.fromisoformat(f"{raw_date}T{raw_time.replace('Z', '+00:00')}")
    except ValueError:
        _LOGGER.debug("Invalid time %r on %s, using all-day event", raw_time, raw_date)
        return day
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_races(races: list[dict[str, Any]]) -> list[F1Session]:
    """Turn the API's list of races into a flat, sorted list of sessions."""
    sessions: list[F1Session] = []
    for race in races:
        try:
            season = int(race["season"])
            round_number = int(race["round"])
            race_name = str(race["raceName"])
        except (KeyError, TypeError, ValueError):
            _LOGGER.debug("Skipping race with missing fields: %s", race)
            continue

        circuit = race.get("Circuit") or {}
        location = circuit.get("Location") or {}
        common = {
            "season": season,
            "round": round_number,
            "race_name": race_name,
            "circuit_name": circuit.get("circuitName", ""),
            "locality": location.get("locality", ""),
            "country": location.get("country", ""),
            "url": race.get("url"),
        }

        for key, (session_type, session_name) in API_SESSION_KEYS.items():
            details = race.get(key)
            if not isinstance(details, dict):
                continue
            start = _parse_start(details.get("date"), details.get("time"))
            if start is None:
                continue
            sessions.append(
                F1Session(
                    session_type=session_type,
                    session_name=session_name,
                    start=start,
                    **common,
                )
            )

        race_start = _parse_start(race.get("date"), race.get("time"))
        if race_start is not None:
            sessions.append(
                F1Session(
                    session_type=SessionType.RACE,
                    session_name=RACE_SESSION_NAME,
                    start=race_start,
                    **common,
                )
            )

    sessions.sort(key=session_sort_key)
    return sessions


def session_sort_key(session: F1Session) -> datetime:
    """Sort all-day sessions at the start of their day (UTC)."""
    if isinstance(session.start, datetime):
        return session.start
    return datetime.combine(session.start, datetime.min.time(), tzinfo=UTC)


class F1ScheduleClient:
    """Fetch season schedules from the Jolpica F1 API."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Initialize the client with Home Assistant's shared HTTP session."""
        self._session = session

    async def async_get_races(self, season: int) -> list[dict[str, Any]]:
        """Return the raw list of races for a season (empty if not yet published)."""
        url = f"{API_BASE_URL}/{season}/races.json"
        try:
            async with asyncio.timeout(API_TIMEOUT):
                response = await self._session.get(
                    url,
                    params={"limit": "100"},
                    headers={"Accept": "application/json"},
                )
                response.raise_for_status()
                payload = await response.json()
        except TimeoutError as err:
            raise F1ApiError(f"Timed out fetching the {season} schedule") from err
        except (aiohttp.ClientError, socket.gaierror) as err:
            raise F1ApiError(f"Error fetching the {season} schedule: {err}") from err
        except ValueError as err:
            raise F1ApiError(f"Invalid JSON for the {season} schedule") from err

        try:
            races = payload["MRData"]["RaceTable"]["Races"]
        except (KeyError, TypeError) as err:
            raise F1ApiError(f"Unexpected response for the {season} schedule") from err
        if not isinstance(races, list):
            raise F1ApiError(f"Unexpected response for the {season} schedule")
        return races
