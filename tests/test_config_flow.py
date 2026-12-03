"""Tests for the config and options flows."""

from __future__ import annotations

import aiohttp
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.f1_calendar.const import CONF_SESSION_TYPES, DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import mock_openf1, openf1_url, season_url


async def test_user_flow(hass: HomeAssistant, mock_api: AiohttpClientMocker) -> None:
    """A user can create a calendar with a subset of sessions."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "  F1 Races  ", CONF_SESSION_TYPES: ["race", "qualifying"]},
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "F1 Races"
    assert result["data"] == {CONF_NAME: "F1 Races"}
    # Stored in a stable order regardless of the order picked.
    assert result["options"] == {CONF_SESSION_TYPES: ["qualifying", "race"]}


async def test_user_flow_requires_a_session(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """At least one session type must be picked."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "F1", CONF_SESSION_TYPES: []}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_SESSION_TYPES: "no_sessions"}


async def test_user_flow_cannot_connect_then_recovers(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, season_2026
) -> None:
    """An unreachable API shows an error and the user can retry."""
    aioclient_mock.get(season_url(2026), exc=aiohttp.ClientError())
    aioclient_mock.get(openf1_url("meetings"), exc=aiohttp.ClientError())
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "F1", CONF_SESSION_TYPES: ["race"]}
    )
    assert result["errors"] == {"base": "cannot_connect"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(season_url(2025), json={"MRData": {"RaceTable": {"Races": []}}})
    aioclient_mock.get(season_url(2026), json=season_2026)
    aioclient_mock.get(season_url(2027), json={"MRData": {"RaceTable": {"Races": []}}})
    mock_openf1(aioclient_mock, {})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "F1", CONF_SESSION_TYPES: ["race"]}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_duplicate_name_aborts(
    hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """Two calendars cannot share a name."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "F1 Calendar", CONF_SESSION_TYPES: ["race"]}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow(
    hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """Session selection can be changed after setup."""
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SESSION_TYPES: []}
    )
    assert result["errors"] == {CONF_SESSION_TYPES: "no_sessions"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SESSION_TYPES: ["race"]}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options == {CONF_SESSION_TYPES: ["race"]}
