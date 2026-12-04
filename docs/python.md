---
title: Python
---

# Python

The integration's code is typed and checked as strictly as Home Assistant's own core. That
sounds like extra work, but it is what lets a kit update, or a new Home Assistant release,
show you what broke before your users do. The rules below are what the checks enforce, and why
they are there:

- **Types and formatting**: `mypy --strict` and ruff catch most mistakes before a test runs.
- **Pins**: a library pinned to another version than Home Assistant's is a broken install
  waiting to happen; a kit test compares them.
- **No downgrade surprises**: data written by a new version must never be misread by an older
  one, after a user goes back a release.
- **Translated errors**: what users see is in their language, and fits Home Assistant's
  dialogs.

<!-- agents -->
- Python 3.14, every signature typed, `mypy --strict` passes; `ruff format` and `ruff check` are
  clean (line length 100).
- `manifest.json` requirements are also pinned, at the same version, in the `test` group of
  `pyproject.toml`; a pin Home Assistant has too (its integrations' requirements, the frontend,
  its constraints) is the same version as Home Assistant's. Kit tests check both.
- Use the kit's shared code instead of writing your own (the kit pages list it).
- Data written by a newer version is never read by an older one: Home Assistant already refuses
  a config entry with a newer major `VERSION` and `Store` data with a newer major version (keep
  minor versions for changes older code can read); the integration's own database files use
  `_kit/sqlite.py`. Bump `VERSION` / the schema version for every change older code would
  misread, and keep a test that opens the previous format.
- Errors users see are translated: raise `ServiceValidationError` / `HomeAssistantError` with
  `translation_domain=DOMAIN`, a `translation_key` from `exceptions` in `translations/en.json`
  and `translation_placeholders`. Repair issues use `issues.<key>` (title and description).
<!-- /agents -->
