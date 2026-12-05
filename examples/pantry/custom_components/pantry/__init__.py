"""Pantry: the integration the documentation's screenshots are taken from (tools/screenshots.py).

Shelves of jars, each shelf given to people with grants; the panel lists them with the kit's
form controls, each shelf with its jars and grants; actions count the jars and add one to the
shopping list (a versioned Store). A dashboard
card shows one shelf's jars, a sensor per shelf counts them, and an Assist tool lists them.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from . import services, websocket
from ._kit.access import AUTOMATIONS, CONTROL, EDIT, EVERYONE, READ, access_of, async_setup_access
from ._kit.cards import async_remove_cards, async_setup_cards
from ._kit.panel import (
    FrontendMissing,
    Panel,
    async_register_panel,
    async_remove_panel,
    async_serve_frontend,
)
from ._kit.remove import async_remove_data
from .const import DOMAIN, TITLE
from .shopping import ShoppingList, shopping_key

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.SENSOR]
type PantryConfigEntry = ConfigEntry[ShoppingList]
PANEL = Panel(domain=DOMAIN, element="pantry-panel", title=TITLE, icon="mdi:archive")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    await async_setup_access(hass, DOMAIN, kinds=["shelf"])
    websocket.async_register_commands(hass)
    services.async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PantryConfigEntry) -> bool:
    # --8<-- [start:first-grants]
    access = access_of(hass, DOMAIN)
    if not access.stored:
        # Admins get nothing they are not granted: the dev user (person.dev) manages all three.
        await access.async_set(
            "shelf:jams", [("person.dev", EDIT), ("person.user", CONTROL), (AUTOMATIONS, READ)]
        )
        await access.async_set("shelf:spices", [("person.dev", EDIT), (EVERYONE, READ)])
        await access.async_set("shelf:pickles", [("person.dev", EDIT)])
    # --8<-- [end:first-grants]
    try:
        version = await async_serve_frontend(hass, PANEL)
        await async_setup_cards(hass, PANEL)
    except FrontendMissing as err:
        raise ConfigEntryError(str(err)) from err
    await async_register_panel(hass, PANEL, version)
    shopping = ShoppingList(hass, entry.entry_id)
    await shopping.async_load()  # a file from a newer release stops the setup (StoreTooNew)
    entry.runtime_data = shopping
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PantryConfigEntry) -> bool:
    async_remove_cards(hass, PANEL)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: PantryConfigEntry) -> None:
    async_remove_panel(hass, PANEL)
    await async_remove_data(hass, entry, entry_stores=[shopping_key(entry.entry_id)])
