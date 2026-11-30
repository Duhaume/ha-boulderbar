"""Configuration via l'UI."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_EXPIRY_MESSAGE,
    CONF_LOCATIONS,
    CONF_NOTIFY,
    CONF_ONE_PER_DAY,
    CONF_PERSON,
    CONF_REDUCED_UNTIL,
    CONF_ZONES,
    DEFAULT_EXPIRY_MESSAGE,
    DEFAULT_ONE_PER_DAY,
    DEFAULT_REDUCED_UNTIL,
    DOMAIN,
    LOCATIONS,
)


def _schema(current: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_LOCATIONS, default=current.get(CONF_LOCATIONS, [])
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=k, label=v) for k, v in LOCATIONS.items()
                    ],
                    multiple=True,
                    mode=selector.SelectSelectorMode.LIST,
                )
            ),
            vol.Optional(
                CONF_PERSON, description={"suggested_value": current.get(CONF_PERSON)}
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="person")),
            vol.Optional(
                CONF_ZONES, default=current.get(CONF_ZONES, [])
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="zone", multiple=True)),
            vol.Optional(
                CONF_NOTIFY, description={"suggested_value": current.get(CONF_NOTIFY)}
            ): selector.TextSelector(),
            vol.Optional(
                CONF_EXPIRY_MESSAGE,
                default=current.get(CONF_EXPIRY_MESSAGE, DEFAULT_EXPIRY_MESSAGE),
            ): selector.TextSelector(),
            vol.Required(
                CONF_REDUCED_UNTIL,
                default=current.get(CONF_REDUCED_UNTIL, DEFAULT_REDUCED_UNTIL),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=24, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_ONE_PER_DAY, default=current.get(CONF_ONE_PER_DAY, DEFAULT_ONE_PER_DAY)
            ): selector.BooleanSelector(),
        }
    )


def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
    data = dict(user_input)
    data[CONF_REDUCED_UNTIL] = int(data[CONF_REDUCED_UNTIL])
    return data


class BoulderBarConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="BoulderBar", data={}, options=_clean(user_input))
        return self.async_show_form(step_id="user", data_schema=_schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return BoulderBarOptionsFlow()


class BoulderBarOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=_clean(user_input))
        return self.async_show_form(
            step_id="init", data_schema=_schema(dict(self.config_entry.options))
        )
