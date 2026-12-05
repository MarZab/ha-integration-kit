"""Config flow of Pantry: one entry, added with a confirmation, and options in a menu."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
)
import probatio

from ._kit.options import OptionsFlowMenu
from .const import (
    CONF_LOW,
    CONF_LOW_JARS,
    CONF_SHELVES,
    CONF_SHOW_EMPTY,
    DEFAULT_LOW_JARS,
    DOMAIN,
    SHELVES,
    TITLE,
)

# --8<-- [start:options]
SHELVES_STEP = probatio.Schema(
    {
        probatio.Required(CONF_SHELVES, default=list(SHELVES)): SelectSelector(
            SelectSelectorConfig(options=list(SHELVES), multiple=True, translation_key="shelf")
        ),
        probatio.Required(CONF_SHOW_EMPTY, default=True): BooleanSelector(),
    }
)
ALERTS_STEP = probatio.Schema(
    {
        probatio.Required(CONF_LOW): section(
            probatio.Schema(
                {
                    probatio.Required(CONF_LOW_JARS, default=DEFAULT_LOW_JARS): NumberSelector(
                        NumberSelectorConfig(min=0, max=20, mode=NumberSelectorMode.BOX)
                    ),
                }
            ),
            {"collapsed": False},
        ),
    }
)


class PantryOptionsFlow(OptionsFlowMenu):
    """Configure shows a menu: Shelves, Alerts, Save."""

    STEPS: ClassVar[Mapping[str, Any]] = {"shelves": SHELVES_STEP, "alerts": ALERTS_STEP}

    async def async_validate(self, step_id: str, user_input: dict[str, Any]) -> dict[str, str]:
        if step_id == "shelves" and not user_input[CONF_SHELVES]:
            return {CONF_SHELVES: "no_shelves"}
        return {}


# --8<-- [end:options]


class PantryConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=TITLE, data={})
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> PantryOptionsFlow:
        return PantryOptionsFlow()
