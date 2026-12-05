"""Diagnostics of Pantry: the entry, its devices and entities, and counts of its shelves and jars,
with secrets redacted (_kit/diagnostics.py). Never the names of the jars."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from ._kit.diagnostics import device_diagnostics, entry_diagnostics
from .const import SHELVES

# --8<-- [start:diagnostics]
# Keys that are secrets or personal, on top of the kit's REDACT
TO_REDACT: set[str] = set()


def _data(entry: ConfigEntry) -> dict[str, Any]:
    shopping = getattr(entry, "runtime_data", None)
    return {
        "shelves": len(SHELVES),
        "jars": sum(sum(shelf["jars"].values()) for shelf in SHELVES.values()),
        "to_buy": len(shopping.items) if shopping else None,
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    return entry_diagnostics(hass, entry, to_redact=TO_REDACT, data=_data(entry))


async def async_get_device_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry, device: DeviceEntry
) -> dict[str, Any]:
    return device_diagnostics(hass, entry, device, to_redact=TO_REDACT)


# --8<-- [end:diagnostics]
