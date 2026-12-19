---
title: Diagnostics
---

# Diagnostics

Source: [_kit/diagnostics.py][] · tests: [tests/kit/test_diagnostics.py][]

A user attaches diagnostics to a bug report: Settings > Devices & services > the integration >
Download diagnostics, or the same on a device's page. The kit fills the download and keeps
secrets out of it. Every integration has it.

!!! when "When to use it"
    **Use it** always: Home Assistant's quality scale asks for diagnostics, and a new component starts with them.

    **Not for** the user's own data (names, notes, pictures): say how much of it there is.

## The download

An integration's `diagnostics.py`:

```python
--8<-- "examples/pantry/custom_components/pantry/diagnostics.py:diagnostics"
```

| Part of the download | What it holds |
|---|---|
| `entry` | the config entry: its data, options and subentries |
| `data` | what you pass: counts, versions, the last update |
| `devices` | each device of the entry, with its entities and their states |
| `entities` | the entry's entities without a device |

A device's download holds that device, its entities and their states.

## What is redacted

The kit has two lists of key names in `_kit/diagnostics.py`: `SECRETS` (passwords, tokens, keys)
and `REDACT` (those, and what tells who or where the user is). `TO_REDACT` in the integration's
`diagnostics.py` adds its own.

| Redacted | How |
|---|---|
| `REDACT`'s keys: passwords, tokens, keys, user names, hosts, URLs, addresses, places, serial numbers, the entry's title and unique id | the value becomes `**REDACTED**`, at any depth |
| the keys in `TO_REDACT` | the same |
| the value of a secret key (`SECRETS` and `TO_REDACT`) | replaced wherever it appears: in a title, a unique id, a URL, your `data` |

Add a key to `TO_REDACT` when the integration keeps something private under another name, such as
`calendar_url`. A value shorter than four characters is redacted by its key only.

## Trying it

`tests/kit/test_diagnostics.py` tries every integration's diagnostics. It gives each secret field
of the config flow's and options flow's first form (each step, when it is a menu) a value, then downloads the entry's and each
device's diagnostics. The test fails when a value shows. A secret field is a password text
selector, or a key in `SECRETS`.

A test of your own reads the download as a user gets it:

```python
from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry

diagnostics = await get_diagnostics_for_config_entry(hass, hass_client, setup_entry)
assert diagnostics["data"] == {"shelves": 3, "jars": 17}
```

<!-- agents -->
- `_kit/diagnostics.py`: the integration's `diagnostics.py` returns `entry_diagnostics(...)` and
  `device_diagnostics(...)`, both with `to_redact=TO_REDACT`.
- `data` is the integration's own state (counts, versions, the last update), never the user's
  data; with a database, `_kit.sqlite.database_info` gives its file, size and version.
- A secret field of the config or options flow's forms that shows in a download fails
  `tests/kit/test_diagnostics.py`: add its key to `TO_REDACT`.
<!-- /agents -->
