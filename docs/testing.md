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
| `mise run test` | the tests, after building the frontend |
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

## Writing a test

These fixtures are ready in every test:

| Fixture | What it is |
|---|---|
| `domain` | the integration's domain |
| `config_entry` | a config entry of the domain, added but not set up |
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

A test that runs over 30 seconds fails. A blocking call in the event loop is reported: move it
into `hass.async_add_executor_job` rather than silence it.

<!-- agents -->
- Python 3.14. Every signature is typed and `mypy --strict` passes.
- `ruff format` and `ruff check` are clean, with a line length of 100.
- `manifest.json` requirements are also pinned, at the same version, in the `test` group of
  `pyproject.toml`. A kit test checks it.
- A pin Home Assistant has too (its integrations' requirements, the frontend, its constraints) is
  the same version as Home Assistant's. A kit test checks it.
- `tests/conftest.py` loads `tests.kit.plugin`. Custom integrations are enabled in every test
  that uses `hass`.
- `domain`, `config_entry` and `setup_entry` are ready. `entry_data`, `entry_options` and
  `entry_subentries` are overridden to change the entry; `entry_subentries` is a list of
  `subentry(type, title, data)` from `tests.kit.plugin`.
- Tests cover behaviour at public boundaries (the config flow, entities, actions, WebSocket
  commands, views), not internals.
- Near-identical tests are one parametrized table.
- Only external I/O is mocked. No test exists just for coverage.
- Tests use no network and no sleeping.
- A bug fix starts with a failing test.
- A test that runs over 30 seconds fails (pytest-timeout).
- pytest runs asyncio in debug mode: a blocking call or a slow callback in the event loop is
  reported. The fix is `hass.async_add_executor_job`, not silencing it.
- Kit tests check brand images, translations (same keys and placeholders in every language),
  translated exceptions and repair issues, actions in `services.yaml`, pins against Home
  Assistant's, `hacs.json`'s minimum, and `kit.toml` against the kit's files.
- Kit tests check what the kit's files need in the component's own `manifest.json`
  (dependencies) and, with a frontend, in `hacs.json` (`zip_release`, `filename`).
  `mise run kit:update` adds those.
<!-- /agents -->
