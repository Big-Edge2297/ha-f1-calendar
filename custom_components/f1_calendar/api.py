"""Clients and parsers for the F1 schedule.

Jolpica F1 (the Ergast successor) is the main source. OpenF1 fills in what
Jolpica does not have: pre-season testing, and seasons Jolpica has not
published yet.
"""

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
    OPENF1_BASE_URL,
    OPENF1_SESSION_NAMES,
    RACE_SESSION_NAME,
    SESSION_DURATIONS,
    SessionType,
)

_LOGGER = logging.getLogger(__name__)


SOURCE_JOLPICA = "Jolpica F1"
SOURCE_OPENF1 = "OpenF1"


class F1ApiError(Exception):
    """Raised when the schedule could not be fetched or understood."""


@dataclass(frozen=True, slots=True)
class F1Session:
    """A single on-track session: part of a race weekend, or a testing day.

    For testing days, ``round`` is the number of the test within the season.
    """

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
    end_time: datetime | None = None
    source: str = SOURCE_JOLPICA

    @property
    def all_day(self) -> bool:
        """Return True when only the date is known (time still to be confirmed)."""
        return not isinstance(self.start, datetime)

    @property
    def end(self) -> datetime | date:
        """Return the end of the session, estimated when the API has none."""
        if isinstance(self.start, datetime):
            if self.end_time is not None:
                return self.end_time
            return self.start + SESSION_DURATIONS[self.session_type]
        return self.start + timedelta(days=1)

    @property
    def uid(self) -> str:
        """Return an identifier that stays the same across refreshes and sources."""
        slug = self.session_name.lower().replace(" ", "_")
        if self.session_type is SessionType.TESTING:
            return f"f1-{self.season}-t{self.round}-{slug}"
        return f"f1-{self.season}-r{self.round:02d}-{slug}"

    @property
    def summary(self) -> str:
        """Return the calendar event title."""
        return f"{self.race_name} – {self.session_name}"

    @property
    def location(self) -> str:
        """Return a human readable location."""
        parts: list[str] = []
        for part in (self.circuit_name, self.locality, self.country):
            if part and part not in parts:
                parts.append(part)
        return ", ".join(parts)

    @property
    def description(self) -> str:
        """Return the calendar event description."""
        if self.session_type is SessionType.TESTING:
            heading = f"Formula 1 {self.season} – Pre-season testing"
        else:
            heading = f"Formula 1 {self.season} – Round {self.round}"
        lines = [heading, f"{self.race_name}: {self.session_name}"]
        if self.all_day:
            lines.append("Start time to be confirmed.")
        if self.source == SOURCE_OPENF1:
            lines.append("Schedule from OpenF1; times may still change.")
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


def _parse_timestamp(value: Any) -> datetime | None:
    """Parse an ISO 8601 timestamp from OpenF1 into an aware UTC datetime."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _LOGGER.debug("Ignoring invalid timestamp %r", value)
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _is_testing(meeting_name: str) -> bool:
    """Return True for pre-season (or in-season) testing meetings."""
    return "testing" in meeting_name.lower()


def parse_openf1(
    meetings: list[dict[str, Any]], sessions: list[dict[str, Any]]
) -> list[F1Session]:
    """Turn OpenF1 meetings and sessions into a flat, sorted list of sessions.

    OpenF1 has no round numbers, so Grand Prix weekends are numbered in date
    order (cancelled ones left out, as Jolpica does). This keeps event IDs the
    same when a season later moves over to Jolpica. Tests are numbered
    separately.
    """
    valid = [
        meeting
        for meeting in meetings
        if isinstance(meeting, dict)
        and "meeting_key" in meeting
        and not meeting.get("is_cancelled")
    ]
    valid.sort(key=lambda meeting: str(meeting.get("date_start", "")))

    numbered: dict[Any, tuple[dict[str, Any], int, bool]] = {}
    round_number = 0
    test_number = 0
    for meeting in valid:
        if _is_testing(str(meeting.get("meeting_name", ""))):
            test_number += 1
            numbered[meeting["meeting_key"]] = (meeting, test_number, True)
        else:
            round_number += 1
            numbered[meeting["meeting_key"]] = (meeting, round_number, False)

    result: list[F1Session] = []
    for session in sessions:
        if not isinstance(session, dict) or session.get("is_cancelled"):
            continue
        info = numbered.get(session.get("meeting_key"))
        if info is None:
            continue
        meeting, number, testing = info
        session_name = str(session.get("session_name", ""))
        if testing:
            session_type = SessionType.TESTING
        elif (mapped := OPENF1_SESSION_NAMES.get(session_name)) is not None:
            session_type = mapped
        else:
            _LOGGER.debug("Skipping unknown OpenF1 session %r", session_name)
            continue

        start = _parse_timestamp(session.get("date_start"))
        if start is None:
            continue
        end = _parse_timestamp(session.get("date_end"))
        if end is not None and end <= start:
            end = None
        try:
            season = int(session.get("year") or meeting.get("year") or start.year)
        except (TypeError, ValueError):
            season = start.year

        result.append(
            F1Session(
                season=season,
                round=number,
                race_name=str(meeting.get("meeting_name", "")),
                session_type=session_type,
                session_name=session_name,
                start=start,
                circuit_name=str(meeting.get("circuit_short_name") or ""),
                locality=str(meeting.get("location") or ""),
                country=str(meeting.get("country_name") or ""),
                url=None,
                end_time=end,
                source=SOURCE_OPENF1,
            )
        )

    result.sort(key=session_sort_key)
    return result


def session_sort_key(session: F1Session) -> datetime:
    """Sort all-day sessions at the start of their day (UTC)."""
    if isinstance(session.start, datetime):
        return session.start
    return datetime.combine(session.start, datetime.min.time(), tzinfo=UTC)


class F1ScheduleClient:
    """Fetch season schedules from Jolpica F1 and OpenF1."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Initialize the client with Home Assistant's shared HTTP session."""
        self._session = session

    async def _async_get_json(
        self,
        url: str,
        params: dict[str, str],
        what: str,
        *,
        not_found_is_empty: bool = False,
    ) -> Any:
        """Fetch a URL and return its decoded JSON."""
        try:
            async with asyncio.timeout(API_TIMEOUT):
                response = await self._session.get(
                    url, params=params, headers={"Accept": "application/json"}
                )
                if not_found_is_empty and response.status == 404:
                    # OpenF1 answers 404 when a query has no results.
                    return []
                response.raise_for_status()
                return await response.json()
        except TimeoutError as err:
            raise F1ApiError(f"Timed out fetching {what}") from err
        except (aiohttp.ClientError, socket.gaierror) as err:
            raise F1ApiError(f"Error fetching {what}: {err}") from err
        except ValueError as err:
            raise F1ApiError(f"Invalid JSON for {what}") from err

    async def async_get_races(self, season: int) -> list[dict[str, Any]]:
        """Return Jolpica's raw list of races for a season (empty if not published)."""
        what = f"the {season} schedule"
        payload = await self._async_get_json(
            f"{API_BASE_URL}/{season}/races.json", {"limit": "100"}, what
        )
        try:
            races = payload["MRData"]["RaceTable"]["Races"]
        except (KeyError, TypeError) as err:
            raise F1ApiError(f"Unexpected response for {what}") from err
        if not isinstance(races, list):
            raise F1ApiError(f"Unexpected response for {what}")
        return races

    async def async_get_openf1(self, season: int) -> dict[str, list[dict[str, Any]]]:
        """Return OpenF1's raw meetings and sessions for a season."""
        result: dict[str, list[dict[str, Any]]] = {}
        for endpoint in ("meetings", "sessions"):
            what = f"OpenF1 {endpoint} for {season}"
            payload = await self._async_get_json(
                f"{OPENF1_BASE_URL}/{endpoint}",
                {"year": str(season)},
                what,
                not_found_is_empty=True,
            )
            if not isinstance(payload, list):
                raise F1ApiError(f"Unexpected response for {what}")
            result[endpoint] = payload
        return result
