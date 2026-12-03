"""Tests for the calendar entity, caching and diagnostics."""

from __future__ import annotations

from typing import Any

import aiohttp
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.f1_calendar.const import CONF_SESSION_TYPES, DOMAIN
from custom_components.f1_calendar.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant.components.calendar import DOMAIN as CALENDAR_DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import openf1_url, season_url

ENTITY_ID = "calendar.f1_calendar"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _get_events(
    hass: HomeAssistant, start: str, end: str
) -> list[dict[str, Any]]:
    response = await hass.services.async_call(
        CALENDAR_DOMAIN,
        "get_events",
        {"entity_id": ENTITY_ID, "start_date_time": start, "end_date_time": end},
        blocking=True,
        return_response=True,
    )
    return response[ENTITY_ID]["events"]


async def test_calendar_state_and_events(
    hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """The entity shows the next session and lists all sessions in a range."""
    await _setup(hass, config_entry)

    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == "off"
    assert state.attributes["message"] == "Australian Grand Prix – Practice 1"
    assert state.attributes["session_type"] == "practice"
    assert state.attributes["round"] == 1
    assert state.attributes["location"].startswith("Albert Park")

    events = await _get_events(
        hass, "2026-03-01T00:00:00+00:00", "2026-03-31T00:00:00+00:00"
    )
    summaries = [event["summary"] for event in events]
    assert len(summaries) == 11  # 5 + 5 + 1 all-day race
    assert "Chinese Grand Prix – Sprint Qualifying" in summaries
    assert events[-1]["start"] == "2026-03-29"  # time to be confirmed

    entry = er.async_get(hass).async_get(ENTITY_ID)
    assert entry is not None
    assert entry.unique_id == config_entry.entry_id


async def test_calendar_filters_by_selected_sessions(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """Only the session types the user picked appear."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="F1 Calendar",
        data={CONF_NAME: "F1 Calendar"},
        options={CONF_SESSION_TYPES: ["sprint", "race"]},
    )
    await _setup(hass, entry)

    state = hass.states.get(ENTITY_ID)
    assert state.attributes["message"] == "Australian Grand Prix – Race"

    events = await _get_events(
        hass, "2026-03-01T00:00:00+00:00", "2026-03-31T00:00:00+00:00"
    )
    assert [event["summary"] for event in events] == [
        "Australian Grand Prix – Race",
        "Chinese Grand Prix – Sprint",
        "Chinese Grand Prix – Race",
        "Japanese Grand Prix – Race",
    ]


async def test_calendar_is_on_during_a_session(
    hass: HomeAssistant,
    mock_api: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    freezer,
) -> None:
    """State is on while a session is running."""
    freezer.move_to("2026-03-08T04:30:00+00:00")
    await _setup(hass, config_entry)
    state = hass.states.get(ENTITY_ID)
    assert state.state == "on"
    assert state.attributes["message"] == "Australian Grand Prix – Race"


async def test_no_upcoming_sessions(
    hass: HomeAssistant,
    mock_api: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    freezer,
) -> None:
    """After the last session the calendar has no current event."""
    freezer.move_to("2026-12-30T12:00:00+00:00")
    await _setup(hass, config_entry)
    state = hass.states.get(ENTITY_ID)
    assert state.state == "off"
    assert "message" not in state.attributes
    assert "session_type" not in state.attributes


async def test_setup_retries_without_api_or_cache(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Setup is retried later when nothing can be loaded."""
    for year in (2025, 2026, 2027):
        aioclient_mock.get(season_url(year), exc=aiohttp.ClientError())
    for endpoint in ("meetings", "sessions"):
        aioclient_mock.get(openf1_url(endpoint), exc=aiohttp.ClientError())
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_cache_is_used_when_api_is_down(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    season_2026: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A restart without internet still shows the cached schedule."""
    hass_storage[f"{DOMAIN}.{config_entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{config_entry.entry_id}",
        "data": {
            "seasons": {"2026": season_2026["MRData"]["RaceTable"]["Races"]},
            "last_fetched": "2026-02-01T00:00:00+00:00",
        },
    }
    for year in (2026, 2027):
        aioclient_mock.get(season_url(year), exc=aiohttp.ClientError())
    # The previous season is not cached, so it is requested too.
    aioclient_mock.get(season_url(2025), exc=aiohttp.ClientError())
    for endpoint in ("meetings", "sessions"):
        aioclient_mock.get(openf1_url(endpoint), exc=aiohttp.ClientError())

    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    state = hass.states.get(ENTITY_ID)
    assert state.attributes["message"] == "Australian Grand Prix – Practice 1"


async def test_fetched_schedule_is_saved_and_entry_removal_cleans_up(
    hass: HomeAssistant,
    mock_api: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
) -> None:
    """The schedule is cached on disk and removed with the entry."""
    await _setup(hass, config_entry)
    key = f"{DOMAIN}.{config_entry.entry_id}"
    await hass.async_block_till_done()
    coordinator = config_entry.runtime_data
    await coordinator.store.async_save(
        {"seasons": coordinator.seasons, "last_fetched": coordinator.last_fetched}
    )
    assert "2026" in hass_storage[key]["data"]["seasons"]
    assert "2027" not in hass_storage[key]["data"]["seasons"]  # not published yet

    assert await hass.config_entries.async_remove(config_entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_diagnostics(
    hass: HomeAssistant,
    mock_api: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> None:
    """Diagnostics report the cache and session counts."""
    await _setup(hass, config_entry)
    result = await async_get_config_entry_diagnostics(hass, config_entry)
    assert result["last_update_success"] is True
    assert result["cached_seasons"] == {"2026": 3}
    assert result["sessions_by_type"] == {
        "practice": 4,
        "qualifying": 2,
        "race": 3,
        "sprint_qualifying": 1,
        "sprint": 1,
    }
    assert result["failed_seasons"] == []
