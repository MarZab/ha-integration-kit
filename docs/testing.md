---
title: Testing
---

# Testing

Source: [tests/kit/][] (the kit's tests), [tests/kit/plugin.py][] (fixtures)

Each component's tests run against the exact Home Assistant release it targets, the same way
Home Assistant's own integrations are tested. You write tests for your integration; the kit adds
its own tests, which check the component against the rules on these pages (translations,
actions, pins), so a missing translation fails here and not in a user's log.

pytest with [pytest-homeassistant](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component)
of the Home Assistant release the component targets; `mise run test` runs it (and builds the
frontend first), `mise run check` adds coverage. The kit's own tests (`tests/kit/`) run in every
component: they test the shared code, and they check the component against the kit's rules
([tests/kit/][]).

<!-- agents -->
- `tests/conftest.py` loads `tests.kit.plugin`: custom integrations are enabled in every test
  that uses `hass`; `domain`, `config_entry` and `setup_entry` are ready (override `entry_data`,
  `entry_options` and `entry_subentries`, a list of `subentry(type, title, data)` from
  `tests.kit.plugin`).
- Test behaviour at public boundaries (the config flow, entities, actions, WebSocket commands,
  views), not internals. Use a parametrized table over near-identical tests. Mock only external
  I/O, and never add tests just for coverage.
- No network and no sleeping in tests; a bug fix starts with a failing test. A test that runs
  over 30 seconds fails (pytest-timeout).
- pytest runs asyncio in debug mode: a blocking call or a slow callback in the event loop is
  reported; fix it (`hass.async_add_executor_job`) rather than silence it.
- Kit tests also check brand images, translations (same keys and placeholders in every
  language), translated exceptions and repair issues, actions in `services.yaml`, pins against
  Home Assistant's, `hacs.json`'s minimum, and `kit.toml` against the kit's files; and what the
  kit's files need in the component's own `manifest.json` (dependencies) and, with a frontend,
  `hacs.json` (`zip_release`, `filename`): `mise run kit:update` adds those.
<!-- /agents -->
