"""Actions: count the jars on a shelf, and add a jar to the shopping list."""

from __future__ import annotations

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
import probatio

from ._kit.access import CONTROL, READ, Need
from ._kit.services import async_register, loaded_runtime_data, service
from .const import DOMAIN, SHELVES
from .shopping import ShoppingList

# --8<-- [start:count]
SHELF_READ = Need(DOMAIN, READ, lambda data: f"shelf:{data['shelf']}")


@service(
    "count",
    {probatio.Required("shelf"): probatio.In(list(SHELVES))},
    response=SupportsResponse.ONLY,
    access=SHELF_READ,
)
async def count(call: ServiceCall) -> ServiceResponse:
    jars = SHELVES[call.data["shelf"]]["jars"]
    return {
        "jars": {name: n for name, n in jars.items()},
        "total": sum(jars.values()),
        "empty": [k for k, v in jars.items() if not v],
    }
    # --8<-- [end:count]


@service(
    "add_to_list",
    {
        probatio.Required("shelf"): probatio.In(list(SHELVES)),
        probatio.Required("jar"): str,
    },
    access=Need(DOMAIN, CONTROL, lambda data: f"shelf:{data['shelf']}"),
)
async def add_to_list(call: ServiceCall) -> None:
    shopping: ShoppingList = loaded_runtime_data(call.hass, DOMAIN)
    await shopping.async_add(call.data["shelf"], call.data["jar"])


# --8<-- [start:register]
def async_register_services(hass: HomeAssistant) -> None:
    async_register(hass, DOMAIN, count, add_to_list)
    # --8<-- [end:register]
