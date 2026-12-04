# Changelog

## 2026.12.0.3

- **Renamed ha-integration-kit** (was ha-component-kit, a name an unrelated React dashboard
  project already uses). The repository moved to `MarZab/ha-integration-kit` and the docs to
  https://marzab.github.io/ha-integration-kit/. A component moves once: set `_src_path` in
  `.copier-answers.yml` to `gh:MarZab/ha-integration-kit`, then `mise run kit:update`.

## 2026.12.0.2

- **Releases** publish again when the version has a CHANGELOG section: the release workflow
  deleted the notes before `gh release create` read them. A test runs the publish step.

## 2026.12.0.1

- **The dev Home Assistant** starts without `default_config` (some twenty integrations fewer:
  discovery, cloud, the recorder with history and logbook, energy, mobile app); Home Assistant
  loads its UI, Settings, people, backups and Assist anyway. The integration logs at debug.
  Onboarding's own integrations (Google Translate, Met, Radio Browser, Shopping List) are
  removed right after it.
- **Tables and rows** (`database` feature): `_kit/rows.py` declares the tables once in Python;
  the schema, the upgrades from every older version, the column lists and the conversion of rows
  come from them, and `Q` builds WHERE clauses with their values as parameters.
  `upgrade_differences` tests the upgrades.
- `kit:status` says "kit" where it said "template".

## 2026.12.0

The first release, for Home Assistant 2026.12.0. The kit's version is the Home Assistant release
it is built for; kit changes before the next one add a fourth number (2026.12.0.1).

- **Start a component** with copier: an integration that passes its own checks and hassfest,
  features chosen in `kit.toml` (panel, database, grants, assist, entities, dev, next_ha), and
  `mise run kit:update` to take the kit's changes (features are added, never removed).
- **Tasks** are mise file tasks in Python, so they run on Linux, macOS and Windows: the kit's in
  `tools/kit/` (`check`, `test`, `lint`, `type`, `hassfest`, `release`, `kit:*`, `dev:*`,
  `frontend:*`), the component's own in `tools/tasks/`. Needs mise 2026.8.13 or newer.
- **Backend**: WebSocket commands and subscriptions (`@command`, `@subscription`), actions
  (`@service`), a database of the integration's own (SQLite with schema upgrades after a copy,
  writes held during a backup, translated disk errors), grants (who may do what with the
  integration's things: people, everyone, automations, voice satellites), Assist tools
  (`@tool`), entities refreshed from the integration's store, and entity renames followed.
- **Frontend**: a Lit + TypeScript + Vite panel on `KitPanel`; typed functions for Home
  Assistant's elements (`Button`, `IconButton`, `Select`, `Input`, `Textarea`, `Switch`,
  `Checkbox`, `Dialog`, `Alert`, `Icon`, `GrantEditor`), native ones in tests; dates that follow
  the user's profile, translations and shared styles; Vitest with a fake `hass`.
- **Development**: a dev Home Assistant in Docker with an admin and a non-admin user,
  `dev:install` through the integration's config flow and subentry flows, screenshots and a
  panel check in Chromium, `devha.py` for scripted checks, `kit:ha` to move to another Home
  Assistant release.
- **Checks**: kit tests for pins against Home Assistant's, brand images, translations and their
  placeholders, translated errors and repair issues, actions in `services.yaml`, `hacs.json`'s
  minimum, and the kit's own files unchanged.
- **CI and releases**: lint (with zizmor, actions pinned by commit), tests, the oldest supported
  Home Assistant, hassfest, HACS, a Windows job and end-to-end checks; a weekly run on the next
  Home Assistant; `mise run release` tags a version and the workflow attaches `<domain>.zip`
  (with the panel built) and any extra files to the GitHub release.
- **Documentation** at https://marzab.github.io/ha-integration-kit/ (also as `llms.txt`), and
  `tools/kit/AGENTS.md` for coding agents, generated from it.
