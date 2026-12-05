"""Actions: count the jars on a shelf."""

from __future__ import annotations

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
import probatio

from ._kit.access import READ, Need
from ._kit.services import async_register, service
from .const import DOMAIN, SHELVES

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


# --8<-- [start:register]
def async_register_services(hass: HomeAssistant) -> None:
    async_register(hass, DOMAIN, count)
    # --8<-- [end:register]
