---
title: Backend utilities
---

# Backend utilities

Smaller parts of the kit, each a feature in `kit.toml` that only some integrations need.

## Entities

Source: [_kit/entity.py][], [_kit/renames.py][] · feature `entities`

### Refreshed from the database

`RefreshingEntity` is an entity whose state needs a query on the integration's own database. It
refreshes after each change, at most once a second during a burst of writes, and waits for a
running refresh before the entity goes away. `refresh_interval` also refreshes it on a timer,
for a state that changes with the clock (jars past their best-before date):

```python
class ExpiredJarsSensor(RefreshingEntity, SensorEntity):
    refresh_interval = timedelta(hours=1)

    @callback
    def _async_listen(self) -> None:
        self.async_on_remove(self._store.async_add_listener(self.async_schedule_refresh))

    async def _async_refresh(self) -> None:
        self._attr_native_value = await self._store.async_count_expired()
        self.async_write_ha_state()
```

!!! when "When to use it"
    **Use it** when an entity's state needs a query on the integration's own database.

    **Not for** data polled from a device (Home Assistant's `DataUpdateCoordinator`), or a state
    worked out from data already in memory (a plain `Entity` is simpler).

### Following renames

Home Assistant updates its own automations when a user renames `person.ana` to `person.anna`,
but not the ids the integration stored. `async_track_renames` calls back for each rename in the
domains you name; `async_rename_unique_ids` moves the integration's own entities along:

```python
entry.async_on_unload(async_track_renames(hass, entry, ["person"], person_renamed))
```

Renames made while the integration is not loaded are not seen.

<!-- agents entities -->
- `_kit/entity.py`: `RefreshingEntity`, an entity refreshed from the integration's own store
  after changes. Data polled from a device or service: Home Assistant's `DataUpdateCoordinator`.
- `_kit/renames.py`: `async_track_renames(hass, entry, domains, action)` calls
  `action(old, new)` when the user renames an entity of those domains; anything that stores
  entity ids (its database, options, its own entities' unique ids with
  `async_rename_unique_ids`) rewrites them, or it points at an id that no longer exists.
<!-- /agents -->

## When the integration is deleted

Source: [_kit/remove.py][] · every integration

Deleting the integration in Settings (Home Assistant asks first) calls `async_remove_entry`,
which the kit's `__init__.py` starts with `await async_remove_data(hass, entry)`. Name what is
the integration's own there:

```python
async def async_remove_entry(hass, entry):
    await async_remove_data(
        hass,
        entry,
        entry_stores=[f"{DOMAIN}.{entry.entry_id}"],      # this entry's own Store
        kept=[hass.config.path(DOMAIN, "pantry.db")],      # the person's records
    )
```

| What | When it goes |
|---|---|
| `entry_stores`, `entry_folders` (inside `.cache/<domain>/`) | with that entry |
| `.cache/<domain>/` (caches, the frontend's copies), `stores`, the grants | with the last entry (ignored discoveries do not count) |
| the paths in `kept` | never, even inside `.cache/<domain>/`: the log says where they stay |

A store the integration saves with `async_delay_save` goes in as its `Store` object, not its
key: removed through that object, the save still waiting is dropped; given as a key, that save
(or Home Assistant's final write at shutdown) writes the file again after it was removed.

Nothing outside `.storage/<domain>.*` and `.cache/<domain>/` can be removed (anything else, and
a key with `/`, `\` or `..`, raises `ValueError`), and the frontend version a page still uses stays until Home Assistant
restarts. Adding the integration again is a new install (`access.stored` is False again).

!!! when "When to keep data"
    **Keep** what people made: a database of their records, files they uploaded. People delete
    and add an integration again to fix a problem; adding it again picks the data up.

    **Remove** what the integration can rebuild or only it uses: caches, its own state in
    `.storage`, per-entry files.

<!-- agents -->
- `_kit/remove.py`: `async_remove_entry` calls `async_remove_data(hass, entry,
  entry_stores=..., entry_folders=..., stores=..., kept=...)`: an entry's own Store keys and
  folders under `.cache/<domain>/` go with it; `.cache/<domain>/`, `stores` and the grants with
  the last entry. A database of people's records is `kept`, never removed. A Store saved with
  `async_delay_save` is passed as the `Store` object (its pending save is dropped), not its key.
<!-- /agents -->
