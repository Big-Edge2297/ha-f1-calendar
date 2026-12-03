"""Tests for the OpenF1 fallback and the pre-season testing option."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.f1_calendar.api import (
    SOURCE_OPENF1,
    F1ApiError,
    F1ScheduleClient,
    parse_openf1,
    parse_races,
)
from custom_components.f1_calendar.const import (
    CONF_SESSION_TYPES,
    DEFAULT_SESSION_TYPES,
    DOMAIN,
    SessionType,
)
from custom_components.f1_calendar.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant.components.calendar import DOMAIN as CALENDAR_DOMAIN
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .conftest import load_openf1, mock_openf1, openf1_url, season_url

ENTITY_ID = "calendar.f1_calendar"
WITH_TESTING = [*DEFAULT_SESSION_TYPES, SessionType.TESTING.value]


def _entry(session_types: list[str]) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="F1 Calendar",
        data={CONF_NAME: "F1 Calendar"},
        options={CONF_SESSION_TYPES: session_types},
    )


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _events(hass: HomeAssistant, start: str, end: str) -> list[dict[str, Any]]:
    response = await hass.services.async_call(
        CALENDAR_DOMAIN,
        "get_events",
        {"entity_id": ENTITY_ID, "start_date_time": start, "end_date_time": end},
        blocking=True,
        return_response=True,
    )
    return response[ENTITY_ID]["events"]


def _openf1_calls(aioclient_mock: AiohttpClientMocker, year: int) -> int:
    return sum(
        1
        for _method, url, _data, _headers in aioclient_mock.mock_calls
        if "openf1" in str(url) and f"year={year}" in str(url)
    )


# --- Parser -----------------------------------------------------------------


def test_parse_openf1_season() -> None:
    """Testing days, round numbers, cancellations and end times are handled."""
    sessions = parse_openf1(**load_openf1(2027))

    assert [(s.session_type, s.session_name) for s in sessions[:2]] == [
        (SessionType.TESTING, "Day 1"),
        (SessionType.TESTING, "Day 2"),
    ]
    day_1 = sessions[0]
    assert day_1.uid == "f1-2027-t1-day_1"
    assert day_1.summary == "Pre-Season Testing – Day 1"
    assert day_1.end == datetime(2027, 2, 24, 12, 0, tzinfo=UTC)
    assert day_1.location == "Sakhir, Bahrain"
    assert "Pre-season testing" in day_1.description
    assert "OpenF1" in day_1.description
    assert day_1.source == SOURCE_OPENF1

    bahrain = [s for s in sessions if s.race_name == "Bahrain Grand Prix"]
    assert [s.session_type for s in bahrain] == [
        SessionType.PRACTICE,
        SessionType.SPRINT_QUALIFYING,
        SessionType.SPRINT,
        SessionType.QUALIFYING,
        SessionType.RACE,
    ]
    assert {s.round for s in bahrain} == {1}
    assert "Round 1" in bahrain[0].description

    # The cancelled meeting is skipped and does not use up a round number,
    # as are the cancelled and unknown sessions.
    saudi = [s for s in sessions if s.race_name == "Saudi Arabian Grand Prix"]
    assert [s.session_name for s in saudi] == ["Qualifying", "Race"]
    assert {s.round for s in saudi} == {2}
    assert not [s for s in sessions if s.race_name == "Cancelled Grand Prix"]

    # A session whose end is not after its start gets the usual length.
    qualifying = saudi[0]
    assert qualifying.end == qualifying.start + timedelta(hours=1)


def test_event_ids_match_across_sources() -> None:
    """A season moving from OpenF1 to Jolpica keeps its event IDs."""
    from_openf1 = parse_openf1(**load_openf1(2027))
    from_jolpica = parse_races(
        [
            {
                "season": "2027",
                "round": "1",
                "raceName": "Bahrain Grand Prix",
                "date": "2027-03-14",
                "time": "15:00:00Z",
                "FirstPractice": {"date": "2027-03-12", "time": "11:30:00Z"},
                "SprintQualifying": {"date": "2027-03-12", "time": "15:30:00Z"},
                "Sprint": {"date": "2027-03-13", "time": "11:00:00Z"},
                "Qualifying": {"date": "2027-03-13", "time": "15:00:00Z"},
            }
        ]
    )
    openf1_ids = {s.uid for s in from_openf1 if s.round == 1 and s.race_name}
    assert {s.uid for s in from_jolpica} <= openf1_ids


def test_parse_openf1_ignores_bad_data() -> None:
    """Rows with missing or broken fields are skipped."""
    meetings: list[Any] = [
        {"meeting_key": 1, "meeting_name": "Test Grand Prix", "year": "bad"},
        {"meeting_name": "No key"},
        "not a dict",
    ]
    sessions: list[Any] = [
        {"meeting_key": 1, "session_name": "Race", "date_start": "nonsense"},
        {"meeting_key": 1, "session_name": "Race", "date_start": None},
        {"meeting_key": 99, "session_name": "Race", "date_start": "2027-01-01T10:00"},
        {
            "meeting_key": 1,
            "session_name": "Race",
            "date_start": "2027-01-01T10:00",
            "year": "bad",
        },
        "not a dict",
    ]
    sessions_out = parse_openf1(meetings, sessions)
    assert len(sessions_out) == 1
    race = sessions_out[0]
    assert race.season == 2027  # taken from the start time
    assert race.start == datetime(2027, 1, 1, 10, 0, tzinfo=UTC)
    assert race.location == ""


# --- Client -----------------------------------------------------------------


async def test_openf1_client(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The client returns meetings and sessions; 404 means no data."""
    mock_openf1(aioclient_mock, {2027: load_openf1(2027)})
    client = F1ScheduleClient(async_get_clientsession(hass))

    data = await client.async_get_openf1(2027)
    assert len(data["meetings"]) == 4
    assert len(data["sessions"]) == 12

    assert await client.async_get_openf1(2030) == {"meetings": [], "sessions": []}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"exc": aiohttp.ClientError()},
        {"status": 401},
        {"json": {"detail": "unexpected"}},
    ],
)
async def test_openf1_client_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, kwargs: dict[str, Any]
) -> None:
    """Problems with OpenF1 raise F1ApiError."""
    aioclient_mock.get(openf1_url("meetings"), **kwargs)
    client = F1ScheduleClient(async_get_clientsession(hass))
    with pytest.raises(F1ApiError):
        await client.async_get_openf1(2027)


# --- Integration --------------------------------------------------------------


@pytest.mark.parametrize("openf1_seasons", [{2027: load_openf1(2027)}])
async def test_openf1_fills_in_a_season_jolpica_lacks(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """2027 comes from OpenF1 while Jolpica has none; testing stays hidden."""
    entry = _entry(DEFAULT_SESSION_TYPES)
    await _setup(hass, entry)

    events = await _events(
        hass, "2027-02-01T00:00:00+00:00", "2027-03-31T00:00:00+00:00"
    )
    summaries = [event["summary"] for event in events]
    assert summaries[0] == "Bahrain Grand Prix – Practice 1"
    assert "Bahrain Grand Prix – Race" in summaries
    assert not [s for s in summaries if "Testing" in s]
    assert "OpenF1" in events[0]["description"]

    # Jolpica has 2026, and testing is off, so OpenF1 is not asked about it.
    assert _openf1_calls(mock_api, 2026) == 0
    assert _openf1_calls(mock_api, 2027) == 2


@pytest.mark.parametrize("openf1_seasons", [{2026: load_openf1(2026)}])
async def test_testing_days_added_to_jolpica_season(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """With testing picked, only testing days come from OpenF1."""
    entry = _entry(WITH_TESTING)
    await _setup(hass, entry)

    state = hass.states.get(ENTITY_ID)
    assert state.attributes["message"] == "Pre-Season Testing – Day 2"
    assert state.attributes["session_type"] == "testing"

    events = await _events(
        hass, "2026-02-01T00:00:00+00:00", "2026-03-31T00:00:00+00:00"
    )
    summaries = [event["summary"] for event in events]
    assert summaries[:2] == ["Pre-Season Testing – Day 1", "Pre-Season Testing – Day 2"]
    # Jolpica's 11 sessions, and OpenF1's own Australian sessions are not doubled.
    assert len(summaries) == 13
    assert summaries.count("Australian Grand Prix – Race") == 1

    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["sources"]["2026"] == "Jolpica F1 + OpenF1 testing"
    assert result["cached_openf1_seasons"] == {"2026": 4}


@pytest.mark.parametrize("openf1_seasons", [{2026: load_openf1(2026)}])
async def test_turning_on_testing_in_options(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """Ticking testing later reloads the calendar with testing days."""
    entry = _entry(DEFAULT_SESSION_TYPES)
    await _setup(hass, entry)
    assert hass.states.get(ENTITY_ID).attributes["session_type"] == "practice"

    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SESSION_TYPES: WITH_TESTING}
    )
    await hass.async_block_till_done()

    assert hass.states.get(ENTITY_ID).attributes["session_type"] == "testing"


async def test_jolpica_takes_over_from_openf1(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    season_2026: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Once Jolpica publishes a season, its data replaces OpenF1's."""
    entry = _entry(DEFAULT_SESSION_TYPES)
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {
            "seasons": {},
            "openf1": {"2027": load_openf1(2027)},
            "last_fetched": "2026-02-01T00:00:00+00:00",
        },
    }
    jolpica_2027 = {
        "MRData": {
            "RaceTable": {
                "Races": [
                    {
                        "season": "2027",
                        "round": "1",
                        "raceName": "Bahrain Grand Prix",
                        "date": "2027-03-14",
                        "time": "15:00:00Z",
                    }
                ]
            }
        }
    }
    aioclient_mock.get(season_url(2025), json={"MRData": {"RaceTable": {"Races": []}}})
    aioclient_mock.get(season_url(2026), json=season_2026)
    aioclient_mock.get(season_url(2027), json=jolpica_2027)
    mock_openf1(aioclient_mock, {})

    await _setup(hass, entry)
    events = await _events(
        hass, "2027-02-01T00:00:00+00:00", "2027-03-31T00:00:00+00:00"
    )
    assert [event["summary"] for event in events] == ["Bahrain Grand Prix – Race"]
    assert "OpenF1" not in events[0]["description"]


@pytest.mark.parametrize("openf1_seasons", [{2027: load_openf1(2027)}])
async def test_openf1_alone_when_jolpica_is_down(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    openf1_seasons: dict[int, Any],
) -> None:
    """If Jolpica cannot be reached at all, OpenF1 is enough to start."""
    for year in (2025, 2026, 2027):
        aioclient_mock.get(season_url(year), exc=aiohttp.ClientError())
    mock_openf1(aioclient_mock, openf1_seasons)

    entry = _entry(DEFAULT_SESSION_TYPES)
    await _setup(hass, entry)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["failed_seasons"] == [2025, 2026, 2027]
    assert result["sources"] == {"2027": "OpenF1"}


async def test_openf1_errors_are_tolerated(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    season_2026: dict[str, Any],
) -> None:
    """An OpenF1 outage does not stop the Jolpica schedule from loading."""
    aioclient_mock.get(season_url(2025), json={"MRData": {"RaceTable": {"Races": []}}})
    aioclient_mock.get(season_url(2026), json=season_2026)
    aioclient_mock.get(season_url(2027), json={"MRData": {"RaceTable": {"Races": []}}})
    for endpoint in ("meetings", "sessions"):
        aioclient_mock.get(openf1_url(endpoint), status=401)

    entry = _entry(WITH_TESTING)
    await _setup(hass, entry)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["failed_openf1_seasons"] == [2025, 2026, 2027]
    assert result["sources"] == {"2026": "Jolpica F1"}


@pytest.mark.parametrize("openf1_seasons", [{2026: load_openf1(2026)}])
async def test_which_seasons_openf1_is_asked_about(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """Seasons before OpenF1's data and a finished, cached season are skipped."""
    entry = _entry(WITH_TESTING)
    await _setup(hass, entry)
    coordinator = entry.runtime_data
    coordinator.openf1["2025"] = load_openf1(2026)

    assert coordinator._openf1_seasons_to_fetch([2022, 2025, 2026, 2027], 2026) == [
        2026,
        2027,
    ]


async def test_setup_works_with_only_openf1(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The setup check passes when Jolpica is down but OpenF1 answers."""
    for year in (2025, 2026, 2027):
        aioclient_mock.get(season_url(year), exc=aiohttp.ClientError())
    mock_openf1(aioclient_mock, {2026: load_openf1(2026)})

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "F1", CONF_SESSION_TYPES: ["race"]}
    )
    await hass.async_block_till_done()
    assert result["type"] == "create_entry"
