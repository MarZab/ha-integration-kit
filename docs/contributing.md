---
title: Changing the kit
---

# Changing the kit

How to work on ha-integration-kit itself: its own tasks, versions, releases and these docs. A
component's tasks are in [Tasks](tasks.md).

```bash
mise run setup
mise run lock        # after changing a kit file: rewrites template/.kit-lock.json
mise run docs        # the site into site/, and template/tools/kit/AGENTS.md from docs/
mise run docs:screenshots   # docs/assets/*.png from Pantry (tools/screenshots/; Docker)
mise run test        # lock current, rendering, lint of the output, copier update
mise run test:full   # generates a component and runs its setup, check and hassfest
mise run release     # tag the newest CHANGELOG.md version, push main and the tag
```

- **Versions** follow Home Assistant: a release is tagged with the Home Assistant version it is
  built for (`ha_version` in `copier.yml`: `v2026.12.0`), and kit changes before the next Home
  Assistant release add a fourth number (`v2026.12.0.1`). Each has a section in `CHANGELOG.md`
  (a test checks the newest matches `ha_version`).
- **Releasing:** `mise run release` checks it all (main, a clean tree, the lock, the files
  generated from Home Assistant's frontend, the tests), tags `v<version>` and pushes `main` and
  the tag after confirmation (`-- --dry-run` changes nothing). Components pick up the newest tag with `mise run kit:update`.
- **Generated from Home Assistant:** `tools/ha_theme.py` (the theme variables,
  `frontend/src/kit/ha-theme.ts`) and `tools/ha_elements.py` (Home Assistant's elements,
  `frontend/src/kit/ha/`) read Home Assistant's frontend at `frontend_version`; run them after
  changing it. Their `--check` runs in the release and weekly in CI
  (`.github/workflows/drift.yaml`, also by hand), and fails when the files differ from what
  Home Assistant's source gives.
- **Docs** are in `docs/`, deployed to GitHub Pages on any push to `main` that changes them
  (`.github/workflows/docs.yaml`), release or not. The agent instructions components get,
  `template/tools/kit/AGENTS.md`, are generated from the pages' rules: change the page, then
  `mise run docs` (a test fails when they differ).
- **The kit's `.venv`**: `mise.toml` points uv at `.venv`, unless `UV_PROJECT_ENVIRONMENT` is
  set already (a sandbox sharing the folder with your machine sets its own; components do the
  same, see [Tasks](tasks.md)).
- **Pins:** uv in `template/mise.toml.jinja`. copier in `pyproject.toml` (the kit's tests),
  `template/tools/kit/scripts/kit.py` (`COPIER_VERSION`) and the copy command in `README.md`
  and `copier.yml`; a test keeps them equal.
