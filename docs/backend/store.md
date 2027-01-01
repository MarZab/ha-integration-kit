---
title: Saved data
---

# Saved data

Source: [_kit/store.py][] · tests: [tests/kit/test_store.py][]

Keep the integration's settings and small state in Home Assistant's `Store`: a JSON file in
`.storage/`, loaded whole and saved whole. The kit adds what Home Assistant leaves to each
integration: an upgrade step per version, a copy before an upgrade, and a refusal, never an
overwrite, of a file a newer release saved. Every integration has it; the kit's grants use it.

!!! when "When to use it"
    **Use it** for settings and state that are read whole: a list of grants, a mapping of
    devices, the order of a slideshow.

    **Not for** records that grow, or that you search or count: use the
    [database](database.md). Not for what the config entry already keeps (the user's choices in
    the config and options flows).

## A store

A store declares its versions and an upgrade step for each. Here a shopping list keeps the jars
to buy; version 1.2 added what was bought:

```python
--8<-- "examples/pantry/custom_components/pantry/shopping.py:store"
```

The entry loads it in `async_setup_entry` and keeps it in `entry.runtime_data`; actions and
commands reach it there. `async_load`, `async_save` and `async_delay_save` are Home Assistant's
own. Name its key in `async_remove_entry` (`entry_stores=`), so deleting the integration removes
the file.

## Versions

| Change | Version | An older release |
|---|---|---|
| adds to the data: a key, a field with a default | the next minor version, 1.2 | reads the file and keeps what it does not know |
| changes its shape: renames, moves, removes | the next major version, 2.1 | refuses the file and writes nothing |

Each step in `UPGRADES` makes its version's data from the version before it. Loading a file runs
the steps after its version, in order, and saves the result.

| The file is | What happens |
|---|---|
| this version | loads as it is |
| older | copied to `.storage/<key>.v<major>.<minor>.<time>`, then upgraded and saved |
| a newer minor version | loads as it is; save it with `keep_unknown(loaded, data)` so the keys it added stay |
| a newer major version | `StoreTooNew`: the integration does not start, and names the version that saved the file |
| older, and the copy or the result cannot be written (a full disk) | `HomeAssistantError`: the integration does not start, and the file stays as it was |

`async_save` raises `HomeAssistantError` when the file cannot be written. In an action the user sees
it. `async_delay_save` only logs it, as nobody waits for it. With `owner=entry` a delayed save is
written when the entry unloads, not lost.

An older release saves a newer minor file back with its own minor version. The newer release
then runs its steps again on data already in their shape: a step must leave such data unchanged,
as `_add_bought` does.

## Trying it

Keep a file saved at every version in `tests/fixtures/stores/<Class>/`, named
`v<major>.<minor>.json`. Copy it from the dev Home Assistant's `.storage/` before you release a
new version. `tests/kit/test_store.py` finds every `VersionedStore` of the integration and checks
that each file loads as the newest version's data. It also saves the newest data at each older
minor version, which finds a step that is not safe to run twice.

<!-- agents -->
- `_kit/store.py`: `VersionedStore[T]` is Home Assistant's `Store` with `VERSION`,
  `MINOR_VERSION` and `UPGRADES = {(major, minor): step}`, constructed with `(hass, key)`.
- `async_save` raises (`WriteError`, `SerializationError`: both `HomeAssistantError`), also out of
  `async_load` after an upgrade; `async_delay_save` logs. `owner=entry` writes a delayed save when the
  entry unloads; without it the file names the integration.
- A minor version only adds; never bump the major for an addition: older releases refuse the file
  with `StoreTooNew` (needs `store_too_new` under `exceptions`).
- `UPGRADES` is checked when the class is declared (`TypeError`): steps start at 1.2 or 2.1, none
  is newer than the current version, and one makes the current version.
- Save with `keep_unknown(loaded, data)` so keys of a newer minor version stay; do not rebuild the
  data from dataclasses on every load.
- A step leaves data already in its shape unchanged: an older release saves newer data back with
  its older minor version.
- Each store has `tests/fixtures/stores/<Class>/v<major>.<minor>.json` for every version, each the
  same data in that version's shape: all must load as the newest one's (`tests/kit/test_store.py`).
<!-- /agents -->
