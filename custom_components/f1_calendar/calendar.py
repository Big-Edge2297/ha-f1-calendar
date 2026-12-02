"""Calendar platform for the F1 Race Calendar integration."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import F1Session
from .const import ALL_SESSION_TYPES, ATTRIBUTION, CONF_SESSION_TYPES, DOMAIN
from .coordinator import F1CalendarConfigEntry, F1CalendarCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: F1CalendarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the F1 calendar entity."""
    async_add_entities([F1CalendarEntity(entry.runtime_data, entry)])


def _to_local(value: datetime | date) -> datetime | date:
    """Convert timed events to the local time zone; keep all-day dates."""
    if isinstance(value, datetime):
        return dt_util.as_local(value)
    return value


def _comparable(value: datetime | date) -> datetime:
    """Return an aware datetime so timed and all-day sessions can be compared."""
    if isinstance(value, datetime):
        return value
    return dt_util.start_of_local_day(value)


class F1CalendarEntity(CoordinatorEntity[F1CalendarCoordinator], CalendarEntity):
    """A calendar with the selected sessions of every F1 race weekend."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_attribution = ATTRIBUTION
    _attr_translation_key = "schedule"

    def __init__(
        self, coordinator: F1CalendarCoordinator, entry: F1CalendarConfigEntry
    ) -> None:
        """Initialize the calendar entity."""
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Jolpica F1",
            model="Race weekend schedule",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://github.com/jolpica/jolpica-f1",
        )

    @property
    def _selected_types(self) -> set[str]:
        """Return the session types the user picked."""
        return set(self._entry.options.get(CONF_SESSION_TYPES, ALL_SESSION_TYPES))

    def _sessions(self) -> list[F1Session]:
        """Return the sessions that match the user's selection."""
        selected = self._selected_types
        return [
            session
            for session in self.coordinator.data or []
            if session.session_type in selected
        ]

    def _next_session(self) -> F1Session | None:
        """Return the session that is on now, or the next one to start."""
        now = dt_util.now()
        for session in self._sessions():
            if _comparable(session.end) > now:
                return session
        return None

    @staticmethod
    def _to_event(session: F1Session) -> CalendarEvent:
        """Convert a session into a calendar event."""
        return CalendarEvent(
            start=_to_local(session.start),
            end=_to_local(session.end),
            summary=session.summary,
            description=session.description,
            location=session.location,
            uid=session.uid,
        )

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next upcoming event."""
        session = self._next_session()
        return self._to_event(session) if session else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Expose details that make automations easier to write."""
        session = self._next_session()
        if session is None:
            return None
        return {
            "season": session.season,
            "round": session.round,
            "race_name": session.race_name,
            "session_type": session.session_type.value,
            "session_name": session.session_name,
            "circuit": session.circuit_name,
            "country": session.country,
        }

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return all selected sessions that overlap the requested range."""
        return [
            self._to_event(session)
            for session in self._sessions()
            if _comparable(session.end) > start_date
            and _comparable(session.start) < end_date
        ]
