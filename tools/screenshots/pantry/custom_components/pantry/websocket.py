"""The panel's command: the shelves the user may read."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
import voluptuous as vol

from ._kit.access import READ, access_of, who_of_connection
from ._kit.websocket import async_register, command
from .const import DOMAIN, SHELVES


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    async_register(hass, ws_shelves)


@command({vol.Required("type"): f"{DOMAIN}/shelves"})
async def ws_shelves(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    who = who_of_connection(connection)
    visible = access_of(hass, DOMAIN).visible(who, READ, [f"shelf:{s}" for s in SHELVES])
    shelves = [
        {"id": key, **SHELVES[key]} for key in (resource.split(":", 1)[1] for resource in visible)
    ]
    connection.send_result(msg["id"], {"shelves": shelves, "admin": connection.user.is_admin})
