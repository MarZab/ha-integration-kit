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
