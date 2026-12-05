"""One sensor per shelf: how many jars are on it."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PantryConfigEntry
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


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PantryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    # The options (Configure): which shelves, and below how many jars a shelf is low. They are
    # missing until the user saves them once.
    shelves = entry.options.get(CONF_SHELVES, list(SHELVES))
    low = entry.options.get(CONF_LOW, {}).get(CONF_LOW_JARS, DEFAULT_LOW_JARS)
    show_empty = entry.options.get(CONF_SHOW_EMPTY, True)
    async_add_entities(
        ShelfJarsSensor(entry, shelf, low=low)
        for shelf in shelves
        if shelf in SHELVES and (show_empty or sum(SHELVES[shelf]["jars"].values()))
    )


class ShelfJarsSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "jars"
    _attr_native_unit_of_measurement = "jars"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: PantryConfigEntry, shelf: str, *, low: float) -> None:
        self._attr_unique_id = f"{entry.entry_id}_{shelf}"
        self._attr_translation_placeholders = {"shelf": SHELVES[shelf]["name"]}
        self._attr_native_value = sum(SHELVES[shelf]["jars"].values())
        self._attr_extra_state_attributes = {"low": self._attr_native_value < low}
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name=TITLE)
