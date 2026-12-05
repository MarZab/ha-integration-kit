"""The panel's command: the shelves the user may read."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
import probatio

from ._kit.access import READ, access_of, who_of_connection
from ._kit.websocket import async_register, command
from .const import DOMAIN, SHELVES


# --8<-- [start:register]
@callback
def async_register_commands(hass: HomeAssistant) -> None:
    async_register(hass, ws_shelves)
    async_register(hass, ws_jars)
    # --8<-- [end:register]


@command({probatio.Required("type"): f"{DOMAIN}/shelves"})
async def ws_shelves(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    who = who_of_connection(connection)
    visible = access_of(hass, DOMAIN).visible(who, READ, [f"shelf:{s}" for s in SHELVES])
    shelves = [
        {"id": key, **SHELVES[key]} for key in (resource.split(":", 1)[1] for resource in visible)
    ]
    connection.send_result(msg["id"], {"shelves": shelves, "admin": connection.user.is_admin})


# --8<-- [start:command]
@command(
    {
        probatio.Required("type"): f"{DOMAIN}/jars",
        probatio.Required("shelf"): probatio.In(list(SHELVES)),
    }
)
async def ws_jars(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """One shelf's jars, for the shelf card; nothing when the user may not read the shelf."""
    who = who_of_connection(connection)
    shelf = msg["shelf"]
    if not access_of(hass, DOMAIN).visible(who, READ, [f"shelf:{shelf}"]):
        connection.send_result(msg["id"], {"name": None, "jars": []})
        return
    jars = [{"name": name, "count": count} for name, count in SHELVES[shelf]["jars"].items()]
    connection.send_result(msg["id"], {"name": SHELVES[shelf]["name"], "jars": jars})
    # --8<-- [end:command]
