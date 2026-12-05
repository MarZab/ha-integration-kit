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

```python
from typing import Any, ClassVar

from ._kit.store import Upgrades, VersionedStore


def _add_colour(data: dict[str, Any]) -> dict[str, Any]:
    return {**data, "notes": [{"colour": "yellow", **n} for n in data["notes"]]}


class NotesStore(VersionedStore[dict[str, Any]]):
    VERSION = 1
    MINOR_VERSION = 2
    UPGRADES: ClassVar[Upgrades] = {
        (1, 2): _add_colour,  # 1.2: notes have a colour
    }


store = NotesStore(hass, f"{DOMAIN}.notes")
data = await store.async_load()  # upgraded; None when there is no file yet
await store.async_save(data)
```

`async_load`, `async_save` and `async_delay_save` are Home Assistant's own.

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
| a newer major version | `StoreTooNew`: the integration does not start, and says which release saved it |

An older release saves a newer minor file back with its own minor version. The newer release
then runs its steps again on data already in their shape: a step must leave such data unchanged,
as `_add_colour` does.

## Trying it

Keep a file saved at every version in `tests/fixtures/stores/<Class>/`, named
`v<major>.<minor>.json`. Copy it from the dev Home Assistant's `.storage/` before you release a
new version. `tests/kit/test_store.py` finds every `VersionedStore` of the integration and checks
that each file loads as the newest version's data. It also saves the newest data at each older
minor version, which finds a step that is not safe to run twice.

<!-- agents -->
- `_kit/store.py`: `VersionedStore[T]` is Home Assistant's `Store` with `VERSION`,
  `MINOR_VERSION` and `UPGRADES: ClassVar[Upgrades] = {(major, minor): step}`; construct it with
  `(hass, key)`.
- A minor version only adds; a major version changes the shape. Never bump the major for an
  addition: older releases refuse the file.
- An upgrade copies the file to `.storage/<key>.v<major>.<minor>.<time>` first and stops when
  the copy cannot be read back.
- A newer major version raises `StoreTooNew` (translated `store_too_new` in
  `translations/en.json` exceptions) and the store writes nothing.
- A newer minor version loads unchanged: save with `keep_unknown(loaded, data)` so keys this
  release does not know stay; do not rebuild the data from dataclasses on every load.
- A step must leave data already in its shape unchanged (an older release saves newer data back
  with its older minor version).
- Each store keeps `tests/fixtures/stores/<Class>/v<major>.<minor>.json` for every version (the
  kit's own in `tests/kit/fixtures/stores/`); `tests/kit/test_store.py` fails without them.
<!-- /agents -->
