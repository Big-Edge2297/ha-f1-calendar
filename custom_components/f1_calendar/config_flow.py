"""Config flow for the F1 Race Calendar integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from homeassistant.util import dt as dt_util

from .api import F1ApiError, F1ScheduleClient
from .const import (
    ALL_SESSION_TYPES,
    CONF_SESSION_TYPES,
    DEFAULT_NAME,
    DEFAULT_SESSION_TYPES,
    DOMAIN,
)
from .coordinator import F1CalendarConfigEntry

SESSION_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=ALL_SESSION_TYPES,
        multiple=True,
        mode=SelectSelectorMode.LIST,
        translation_key=CONF_SESSION_TYPES,
    )
)


def _sessions_schema(default: list[str]) -> vol.Schema:
    """Return the schema for picking session types."""
    return vol.Schema(
        {vol.Required(CONF_SESSION_TYPES, default=default): SESSION_SELECTOR}
    )


def _ordered(selected: list[str]) -> list[str]:
    """Keep the stored selection in a stable order."""
    return [session for session in ALL_SESSION_TYPES if session in selected]


async def _async_can_connect(client: F1ScheduleClient) -> bool:
    """Return True when at least one schedule source answers."""
    year = dt_util.now().year
    try:
        await client.async_get_races(year)
    except F1ApiError:
        pass
    else:
        return True
    try:
        await client.async_get_openf1(year)
    except F1ApiError:
        return False
    return True


class F1CalendarConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the setup of an F1 calendar."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a name and the sessions to include."""
        errors: dict[str, str] = {}

        if user_input is not None:
            name = user_input[CONF_NAME].strip() or DEFAULT_NAME
            selected = _ordered(user_input[CONF_SESSION_TYPES])
            self._async_abort_entries_match({CONF_NAME: name})

            if not selected:
                errors[CONF_SESSION_TYPES] = "no_sessions"
            elif not await _async_can_connect(
                F1ScheduleClient(async_get_clientsession(self.hass))
            ):
                errors["base"] = "cannot_connect"

            if not errors:
                return self.async_create_entry(
                    title=name,
                    data={CONF_NAME: name},
                    options={CONF_SESSION_TYPES: selected},
                )

        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)
                ): TextSelector(),
                vol.Required(
                    CONF_SESSION_TYPES,
                    default=defaults.get(CONF_SESSION_TYPES, DEFAULT_SESSION_TYPES),
                ): SESSION_SELECTOR,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: F1CalendarConfigEntry,
    ) -> F1CalendarOptionsFlow:
        """Return the options flow."""
        return F1CalendarOptionsFlow()


class F1CalendarOptionsFlow(OptionsFlow):
    """Change which sessions are shown."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the session picker."""
        errors: dict[str, str] = {}
        if user_input is not None:
            selected = _ordered(user_input[CONF_SESSION_TYPES])
            if selected:
                return self.async_create_entry(data={CONF_SESSION_TYPES: selected})
            errors[CONF_SESSION_TYPES] = "no_sessions"

        current = self.config_entry.options.get(
            CONF_SESSION_TYPES, DEFAULT_SESSION_TYPES
        )
        return self.async_show_form(
            step_id="init", data_schema=_sessions_schema(current), errors=errors
        )
