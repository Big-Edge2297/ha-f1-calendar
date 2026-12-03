"""Shared fixtures for the F1 Race Calendar tests."""

from __future__ import annotations

from collections.abc import Generator
import json
from pathlib import Path
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.f1_calendar.const import (
    API_BASE_URL,
    CONF_SESSION_TYPES,
    DEFAULT_SESSION_TYPES,
    DOMAIN,
    OPENF1_BASE_URL,
)
from homeassistant.const import CONF_NAME

FIXTURES = Path(__file__).parent / "fixtures"
EMPTY_SEASON: dict[str, Any] = {"MRData": {"RaceTable": {"Races": []}}}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load the integration from custom_components in every test."""


@pytest.fixture(autouse=True)
def frozen_time(freezer) -> None:
    """Pin "now" to the start of the 2026 season."""
    freezer.move_to("2026-03-01T12:00:00+00:00")


@pytest.fixture
def season_2026() -> dict[str, Any]:
    """Return the sample 2026 schedule."""
    return json.loads((FIXTURES / "season_2026.json").read_text())


def season_url(year: int) -> str:
    """Return the Jolpica API URL for a season."""
    return f"{API_BASE_URL}/{year}/races.json"


def openf1_url(endpoint: str) -> str:
    """Return an OpenF1 API URL."""
    return f"{OPENF1_BASE_URL}/{endpoint}"


def load_openf1(year: int) -> dict[str, list[dict[str, Any]]]:
    """Return the sample OpenF1 meetings and sessions for a season."""
    return json.loads((FIXTURES / f"openf1_{year}.json").read_text())


def mock_openf1(
    aioclient_mock: AiohttpClientMocker,
    seasons: dict[int, dict[str, list[dict[str, Any]]]],
) -> None:
    """Serve the given OpenF1 seasons; everything else is "no results" (404)."""
    for year, data in seasons.items():
        for endpoint in ("meetings", "sessions"):
            aioclient_mock.get(
                openf1_url(endpoint), params={"year": str(year)}, json=data[endpoint]
            )
    for endpoint in ("meetings", "sessions"):
        aioclient_mock.get(
            openf1_url(endpoint), status=404, json={"detail": "No results found."}
        )


@pytest.fixture
def openf1_seasons() -> dict[int, dict[str, list[dict[str, Any]]]]:
    """Return the OpenF1 seasons to serve; override with parametrize."""
    return {}


@pytest.fixture
def mock_api(
    aioclient_mock: AiohttpClientMocker,
    season_2026: dict[str, Any],
    openf1_seasons: dict[int, dict[str, list[dict[str, Any]]]],
) -> Generator[AiohttpClientMocker]:
    """Serve Jolpica 2026 from the fixture, empty 2025 and 2027, and OpenF1."""
    aioclient_mock.get(season_url(2025), json=EMPTY_SEASON)
    aioclient_mock.get(season_url(2026), json=season_2026)
    aioclient_mock.get(season_url(2027), json=EMPTY_SEASON)
    mock_openf1(aioclient_mock, openf1_seasons)
    yield aioclient_mock


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return a config entry with the default sessions (everything but testing)."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="F1 Calendar",
        data={CONF_NAME: "F1 Calendar"},
        options={CONF_SESSION_TYPES: DEFAULT_SESSION_TYPES},
    )
