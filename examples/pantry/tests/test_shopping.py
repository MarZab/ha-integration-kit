"""The shopping list: an action adds a jar, and the list is kept across a reload."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.pantry._kit.access import AUTOMATIONS, CONTROL, access_of
from custom_components.pantry.const import DOMAIN
from custom_components.pantry.shopping import shopping_key


async def test_a_jar_added_to_the_list_is_kept(
    hass: HomeAssistant, setup_entry: MockConfigEntry, hass_storage: dict[str, Any]
) -> None:
    # a call without a user is an automation's: it needs control of the shelf
    await access_of(hass, DOMAIN).async_set("shelf:jams", [(AUTOMATIONS, CONTROL)])
    await hass.services.async_call(
        DOMAIN, "add_to_list", {"shelf": "jams", "jar": "Plum"}, blocking=True
    )
    saved = hass_storage[shopping_key(setup_entry.entry_id)]
    assert (saved["version"], saved["minor_version"]) == (1, 2)
    assert saved["data"] == {"items": [{"shelf": "jams", "jar": "Plum"}], "bought": []}

    assert await hass.config_entries.async_reload(setup_entry.entry_id)
    await hass.async_block_till_done()
    assert setup_entry.runtime_data.items == [{"shelf": "jams", "jar": "Plum"}]
