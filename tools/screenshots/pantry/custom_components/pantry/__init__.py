"""Pantry: the integration the documentation's screenshots are taken from (tools/screenshots.py).

Shelves of jars, each shelf given to people with grants; the panel lists them with the kit's
form controls, each shelf with its jars and grants, and one action counts the jars.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from . import services, websocket
from ._kit.access import AUTOMATIONS, CONTROL, EDIT, EVERYONE, READ, async_setup_access
from ._kit.panel import (
    FrontendMissing,
    Panel,
    async_register_panel,
    async_remove_panel,
    async_serve_frontend,
)
from .const import DOMAIN, TITLE

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PANEL = Panel(domain=DOMAIN, element="pantry-panel", title=TITLE, icon="mdi:archive")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    access = await async_setup_access(hass, DOMAIN, kinds=["shelf"])
    if not access.grants:
        # Admins get nothing they are not granted: the dev user (person.dev) manages all three.
        await access.async_set(
            "shelf:jams", [("person.dev", EDIT), ("person.user", CONTROL), (AUTOMATIONS, READ)]
        )
        await access.async_set("shelf:spices", [("person.dev", EDIT), (EVERYONE, READ)])
        await access.async_set("shelf:pickles", [("person.dev", EDIT)])
    websocket.async_register_commands(hass)
    services.async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    try:
        version = await async_serve_frontend(hass, PANEL)
    except FrontendMissing as err:
        raise ConfigEntryError(str(err)) from err
    await async_register_panel(hass, PANEL, version)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    async_remove_panel(hass, PANEL)
