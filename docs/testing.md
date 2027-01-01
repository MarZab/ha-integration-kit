---
title: Testing
---

# Testing

Source: [tests/kit/][] (the kit's tests), [tests/kit/plugin.py][] (fixtures)

Each component's tests run against the exact Home Assistant release it targets, the same way
Home Assistant's own integrations are tested. You write tests for your integration. The kit adds
its own, so a missing translation fails here and not in a user's log.

## Running the tests

The tests are pytest with
pytest-homeassistant, Home Assistant's own test package, of the Home Assistant release the
component targets.

| Task | What it runs |
|---|---|
| `mise run test` | the tests; with a frontend, after building it |
| `mise run check` | the tests with coverage, and the other checks CI runs |

The kit's own tests, in `tests/kit/`, run in every component. They test the kit's shared code.
They also check the component against the rules on these pages, such as translations in every
language.

The code is checked as strictly as Home Assistant's own core, so a kit update or a new Home
Assistant release shows what broke before your users see it:

| Check | Why |
|---|---|
| `mypy --strict` and ruff | they catch most mistakes before a test runs |
| a library pinned to Home Assistant's version | another version is a broken install waiting to happen |

## Home Assistant versions

```bash
mise run kit:ha -- 2027.1.0                  # tests and the dev HA on another release
mise run kit:ha -- 2027.2.0 --min 2027.1.0  # and the oldest supported (hacs.json)
mise run kit:lock -- --upgrade               # newer packages, as far as Home Assistant allows
mise run kit:ha -- beta --trial              # only run the tests on the newest beta
HASSFEST_VERSION=beta mise run hassfest      # its hassfest (without: that of the tests' version)
```

hassfest's copy of Home Assistant is about 1 GB for each version. All your components share it, in
your cache folder (`KIT_HASSFEST_CACHE` names another one). A version nobody used for two weeks is
deleted.

## Writing a test

These fixtures are ready in every test:

| Fixture | What it is |
|---|---|
| `domain` | the integration's domain |
| `config_entry` | a config entry of the domain at the config flow's version, added but not set up |
| `setup_entry` | that entry, set up, failing the test when setup fails |

Override `entry_data`, `entry_options` or `entry_subentries` to change the entry. A subentry
comes from `subentry(type, title, data)`:

```python
import pytest
from homeassistant.config_entries import ConfigSubentryData

from tests.kit.plugin import subentry


@pytest.fixture
def entry_subentries() -> list[ConfigSubentryData]:
    return [subentry("inbox", "Family", {"address": "family@example.com"})]
```

An entry a test makes itself needs the config flow's version too: `entry_version(DOMAIN)`, from the
same module, returns `(version, minor_version)`. Until an entry with an older version is set up, Home
Assistant 2027.1 and newer refuse its options, reconfigure and subentry flows.

A test that runs over 30 seconds fails. A blocking call in the event loop is reported: move it
into `hass.async_add_executor_job` rather than silence it.

<!-- agents -->
- Python 3.14. Every signature is typed and `mypy --strict` passes.
- `ruff format` and `ruff check` are clean, with a line length of 100.
- `manifest.json` requirements are also pinned, at the same version, in the `test` group of
  `pyproject.toml`. A kit test checks it.
- A pin Home Assistant has too (its integrations' requirements, the frontend, its constraints) is
  the same version as Home Assistant's. A kit test checks it.
- `tests/conftest.py` loads `tests.kit.plugin`: custom integrations are enabled in every test, and
  `domain`, `config_entry` and `setup_entry` are ready.
- Tests change the entry by overriding `entry_data`, `entry_options` or `entry_subentries` (a list
  of `subentry(type, title, data)`).
- Every config, options and subentry flow step a test shows needs its texts in
  `translations/en.json` (`check_flow_translations`, autouse), or the test fails.
- `hass_config_dir` is a temporary folder per test: what the integration writes with
  `hass.config.path()` stays out of the repository.
- A test that runs over 30 seconds fails (pytest-timeout).
- pytest runs asyncio in debug mode: a blocking call or a slow callback in the event loop is
  reported. The fix is `hass.async_add_executor_job`, not silencing it.
- Kit tests check brand images, translations (same keys and placeholders in every language),
  translated exceptions and repair issues, actions in `services.yaml` and `hacs.json`'s minimum.
- `uv.lock` has the package versions Home Assistant fixes: `mise run kit:lock` writes them into
  `pyproject.toml` (`constraint-dependencies`, not edited by hand) and locks. After adding a
  requirement run it instead of `uv lock`; `-- --upgrade` takes newer versions of the others.
- `mise run kit:ha -- <version> [--min <version>]` moves the tests and the dev Home Assistant.
<!-- /agents -->
