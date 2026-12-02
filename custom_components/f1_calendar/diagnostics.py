"""Diagnostics support for the F1 Race Calendar integration."""

from __future__ import annotations

from collections import Counter
from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import F1CalendarConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: F1CalendarConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry (no personal data is involved)."""
    coordinator = entry.runtime_data
    sessions = coordinator.data or []
    return {
        "options": dict(entry.options),
        "last_update_success": coordinator.last_update_success,
        "last_fetched": coordinator.last_fetched,
        "failed_seasons": coordinator.failed_seasons,
        "cached_seasons": {
            season: len(races) for season, races in coordinator.seasons.items()
        },
        "sessions_by_type": dict(
            Counter(session.session_type.value for session in sessions)
        ),
        "next_sessions": [
            {"uid": session.uid, "start": str(session.start)}
            for session in sessions[:5]
        ],
    }
