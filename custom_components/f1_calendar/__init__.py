"""The F1 Race Calendar integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from .api import F1ScheduleClient
from .const import DOMAIN, STORAGE_VERSION
from .coordinator import F1CalendarConfigEntry, F1CalendarCoordinator

PLATFORMS: list[Platform] = [Platform.CALENDAR]


async def async_setup_entry(hass: HomeAssistant, entry: F1CalendarConfigEntry) -> bool:
    """Set up F1 Race Calendar from a config entry."""
    client = F1ScheduleClient(async_get_clientsession(hass))
    coordinator = F1CalendarCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def _async_reload_entry(
    hass: HomeAssistant, entry: F1CalendarConfigEntry
) -> None:
    """Reload when the session selection changes."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: F1CalendarConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: F1CalendarConfigEntry) -> None:
    """Delete the cached schedule when the entry is removed."""
    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
