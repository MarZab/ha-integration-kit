"""One sensor per shelf: how many jars are on it."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PantryConfigEntry
from .const import DOMAIN, SHELVES, TITLE


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PantryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(ShelfJarsSensor(entry, shelf) for shelf in SHELVES)


class ShelfJarsSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "jars"
    _attr_native_unit_of_measurement = "jars"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: PantryConfigEntry, shelf: str) -> None:
        self._attr_unique_id = f"{entry.entry_id}_{shelf}"
        self._attr_translation_placeholders = {"shelf": SHELVES[shelf]["name"]}
        self._attr_native_value = sum(SHELVES[shelf]["jars"].values())
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name=TITLE)
