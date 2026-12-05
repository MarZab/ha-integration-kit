---
title: Backend utilities
---

# Backend utilities

Smaller parts of the kit that only some integrations need. Each is a feature in `kit.toml`,
except the cleanup on delete, which every integration has.

## Entities

Source: [_kit/entity.py][], [_kit/renames.py][] · feature `entities`

### Refreshed from the database

!!! when "When to use it"
    **Use it** when an entity's state needs a query on the integration's own database.

    **Not for** data polled from a device: use Home Assistant's `DataUpdateCoordinator`. A state
    worked out from data already in memory is simpler as a plain `Entity`.

`RefreshingEntity` refreshes its state after each change. During a burst of writes it
refreshes at most once a second. This sensor counts the jars past their best-before date:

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

| You write | What it is for |
|---|---|
| `_async_listen()` | subscribing to the changes that call for a refresh, with `async_schedule_refresh` |
| `_async_refresh()` | working out the state and writing it |
| `refresh_interval` | also refreshing on a timer, for a state that changes with the clock |

`self._store` is the integration's own store, from `entry.runtime_data`, and its listeners are
yours too: the kit has no store. A [database](database.md) store calls its listeners after each
write. The sensor platform is forwarded as in any integration.

In a test, a change within a second of the last refresh shows only after the cooldown. Move the
clock on with `async_fire_time_changed(hass, utcnow() + timedelta(seconds=2))`.

### Following renames

Home Assistant updates its own automations when a user renames `person.ana` to `person.anna`.
It does not update the ids the integration stored. `async_track_renames` calls back for each
rename in the domains you name:

```python
entry.async_on_unload(async_track_renames(hass, entry, ["person"], person_renamed))
```

`async_rename_unique_ids` moves the integration's own entities along.

Renames made while the integration is not loaded are not seen. If that matters, check the
stored ids against the entity registry at setup.

<!-- agents entities -->
- `_kit/entity.py`: `RefreshingEntity` is an entity refreshed from the integration's own store
  after changes.
- `RefreshingEntity` refreshes at once, then at most once per cooldown (a second) during a burst
  of changes.
- `RefreshingEntity` waits for a running refresh before the entity goes away.
- Data polled from a device or service uses Home Assistant's `DataUpdateCoordinator`.
- `_kit/renames.py`: `async_track_renames(hass, entry, domains, action)` calls
  `action(old, new)` when the user renames an entity of those domains.
- Anything that stores entity ids rewrites them in the rename action, or it points at an id that
  no longer exists: its database, its options, and its own entities' unique ids with
  `async_rename_unique_ids`.
<!-- /agents -->

## Errors users see

An error a user sees is in their language and fits Home Assistant's dialogs. Raise
`ServiceValidationError` for a wrong request, or `HomeAssistantError` for anything else, with
its text in `translations/en.json`:

```python
raise ServiceValidationError(
    translation_domain=DOMAIN,
    translation_key="shelf_full",
    translation_placeholders={"shelf": shelf},
)
```

```json
{"exceptions": {"shelf_full": {"message": "The {shelf} shelf is full."}}}
```

The panel, actions and Assist show the translated text.

<!-- agents -->
- Errors users see are translated: `ServiceValidationError` or `HomeAssistantError` with
  `translation_domain=DOMAIN`, a `translation_key` from `exceptions` in `translations/en.json`
  and `translation_placeholders`.
- Repair issues use `issues.<key>`, with a title and a description.
<!-- /agents -->

## When the integration is deleted

Source: [_kit/remove.py][] · every integration

Deleting the integration in Settings calls `async_remove_entry`. A new component's `__init__.py`
starts it with `await async_remove_data(hass, entry)`. Name what is the integration's own
there:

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
| `entry_stores` | with that entry |
| `entry_folders`, inside `.cache/<domain>/` | with that entry |
| `stores` | with the last entry |
| `.cache/<domain>/`, with caches and the frontend's copies | with the last entry |
| the grants | with the last entry |
| the paths in `kept` | never, even inside `.cache/<domain>/` |

Ignored discoveries do not count as entries. The log says where the `kept` paths stay.

Give a store the integration saves with `async_delay_save` as its `Store` object, not its key.
Removed through that object, the save still waiting is dropped. Given as a key, that save writes
the file again after it was removed. So does Home Assistant's final write at shutdown.

Only `.storage/<domain>.*` and `.cache/<domain>/` can be removed. Anything else raises
`ValueError`, and so does a key with `..` in it.

Adding the integration again is a new install: `access.stored` is False again.

!!! when "When to keep data"
    **Keep** what people made, such as a database of their records. People delete and add an
    integration again to fix a problem, and adding it again picks the data up.

    **Remove** what the integration can rebuild or only it uses, such as caches.

<!-- agents -->
- `_kit/remove.py`: `async_remove_entry` calls `async_remove_data(hass, entry,
  entry_stores=..., entry_folders=..., stores=..., kept=...)`.
- Home Assistant asks before it deletes the integration, then calls `async_remove_entry`.
- An entry's own Store keys and folders under `.cache/<domain>/` go with that entry.
- `.cache/<domain>/`, `stores` and the grants go with the last entry. Ignored discoveries do not
  count.
- A database of people's records is `kept`, never removed. The log says where it stays.
- A Store saved with `async_delay_save` is passed as the `Store` object (its pending save is
  dropped), not its key.
- Nothing outside `.storage/<domain>.*` and `.cache/<domain>/` is removed. Anything else, and a
  key with `/`, `\` or `..`, raises `ValueError`.
- The frontend version a page still uses stays until Home Assistant restarts.
- What the integration can rebuild or only it uses is removed: caches, its own state in
  `.storage`, per-entry files.
<!-- /agents -->
