"""Tests for the schedule parser and API client."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import aiohttp
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.f1_calendar.api import F1ApiError, F1ScheduleClient, parse_races
from custom_components.f1_calendar.const import SessionType
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .conftest import season_url


def test_parse_normal_and_sprint_weekends(season_2026: dict[str, Any]) -> None:
    """Every session of both weekend formats is found and sorted."""
    sessions = parse_races(season_2026["MRData"]["RaceTable"]["Races"])

    australia = [s for s in sessions if s.round == 1]
    assert [s.session_name for s in australia] == [
        "Practice 1",
        "Practice 2",
        "Practice 3",
        "Qualifying",
        "Race",
    ]

    china = [s for s in sessions if s.round == 2]
    assert [s.session_type for s in china] == [
        SessionType.PRACTICE,
        SessionType.SPRINT_QUALIFYING,
        SessionType.SPRINT,
        SessionType.QUALIFYING,
        SessionType.RACE,
    ]

    race = australia[-1]
    assert race.start == datetime(2026, 3, 8, 4, 0, tzinfo=UTC)
    assert race.end == race.start + timedelta(hours=2)
    assert race.summary == "Australian Grand Prix – Race"
    assert race.location == "Albert Park Grand Prix Circuit, Melbourne, Australia"
    assert race.uid == "f1-2026-r01-race"
    assert "Round 1" in race.description


def test_missing_time_becomes_all_day(season_2026: dict[str, Any]) -> None:
    """A session without a confirmed time is an all-day event."""
    sessions = parse_races(season_2026["MRData"]["RaceTable"]["Races"])
    japan = [s for s in sessions if s.round == 3]
    assert len(japan) == 1
    assert japan[0].all_day
    assert japan[0].start == date(2026, 3, 29)
    assert japan[0].end == date(2026, 3, 30)
    assert "to be confirmed" in japan[0].description


def test_sprint_shootout_and_bad_data() -> None:
    """2023's sprint shootout counts as sprint qualifying; junk is skipped."""
    races = [
        {
            "season": "2023",
            "round": "4",
            "raceName": "Azerbaijan Grand Prix",
            "date": "2023-04-30",
            "time": "11:00:00Z",
            "SprintShootout": {"date": "2023-04-29", "time": "08:30:00Z"},
            "Qualifying": {"date": "not-a-date", "time": "13:00:00Z"},
            "Sprint": {"date": "2023-04-29", "time": "garbage"},
        },
        {"season": "2023", "raceName": "No round"},
    ]
    sessions = parse_races(races)
    assert [s.session_name for s in sessions] == ["Sprint", "Sprint Shootout", "Race"]
    assert sessions[1].session_type is SessionType.SPRINT_QUALIFYING
    assert sessions[0].all_day  # invalid time falls back to the date
    assert sessions[0].location == ""


async def test_client_success(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """The client returns the list of races."""
    client = F1ScheduleClient(async_get_clientsession(hass))
    races = await client.async_get_races(2026)
    assert len(races) == 3


@pytest.mark.parametrize(
    "kwargs",
    [
        {"exc": aiohttp.ClientError()},
        {"exc": TimeoutError()},
        {"status": 500},
        {"text": "not json"},
        {"json": {"MRData": {}}},
        {"json": {"MRData": {"RaceTable": {"Races": "nope"}}}},
    ],
)
async def test_client_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, kwargs: dict[str, Any]
) -> None:
    """Network and format problems raise F1ApiError."""
    aioclient_mock.get(season_url(2026), **kwargs)
    client = F1ScheduleClient(async_get_clientsession(hass))
    with pytest.raises(F1ApiError):
        await client.async_get_races(2026)
