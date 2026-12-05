"""The shopping list: jars to buy, kept in .storage/pantry.<entry id>.shopping."""

from __future__ import annotations

from typing import Any, ClassVar

from homeassistant.core import HomeAssistant

from ._kit.store import Upgrades, VersionedStore, keep_unknown
from .const import DOMAIN


# --8<-- [start:store]
def _add_bought(data: dict[str, Any]) -> dict[str, Any]:
    # 1.2: what was bought, kept apart from what is still to buy. Safe to run twice: an older
    # release saves 1.2 data back as 1.1, and this step runs on it again.
    return {**data, "bought": data.get("bought", [])}


class ShoppingStore(VersionedStore[dict[str, Any]]):
    VERSION = 1
    MINOR_VERSION = 2
    UPGRADES: ClassVar[Upgrades] = {(1, 2): _add_bought}


class ShoppingList:
    """Jars to buy, by shelf. Loaded when the entry is set up, saved on every change."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self.store = ShoppingStore(hass, shopping_key(entry_id))
        self._loaded: dict[str, Any] | None = None
        self.items: list[dict[str, str]] = []
        self.bought: list[dict[str, str]] = []

    async def async_load(self) -> None:
        self._loaded = await self.store.async_load()  # None before the first save
        self.items = list((self._loaded or {}).get("items", []))
        self.bought = list((self._loaded or {}).get("bought", []))

    async def async_add(self, shelf: str, jar: str) -> None:
        item = {"shelf": shelf, "jar": jar}
        if item not in self.items:
            self.items.append(item)
            # keys a newer release added stay in the file
            data = {"items": self.items, "bought": self.bought}
            await self.store.async_save(keep_unknown(self._loaded, data))
            # --8<-- [end:store]


def shopping_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.shopping"
