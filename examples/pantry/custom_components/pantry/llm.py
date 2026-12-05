"""Pantry's Assist tool: the jars on the shelves the asker may read."""

from __future__ import annotations

from typing import Any

# --8<-- [start:imports]
from homeassistant.components.llm import LLMTools
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.llm import LLM_API_ASSIST, LLMContext
import probatio

from ._kit.llm import exposed, tool

# --8<-- [end:imports]
from .const import DOMAIN, SHELVES


# --8<-- [start:tool]
@tool(
    DOMAIN,
    "jars",
    "The jars on a shelf of the pantry, and how many of each are left.",
    {probatio.Required("shelf"): probatio.In(list(SHELVES))},
)
async def jars(hass: HomeAssistant, args: dict[str, Any], llm_context: LLMContext) -> Any:
    shelf = SHELVES[args["shelf"]]
    return {"shelf": shelf["name"], "jars": shelf["jars"]}
    # --8<-- [end:tool]


# --8<-- [start:offer]
@callback
def async_get_tools(hass: HomeAssistant, llm_context: LLMContext, api_id: str) -> LLMTools | None:
    if api_id != LLM_API_ASSIST or not exposed(hass, DOMAIN, llm_context):
        return None
    return LLMTools(tools=[jars])
    # --8<-- [end:offer]
