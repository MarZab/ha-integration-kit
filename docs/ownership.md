---
title: Who owns what
---

# Who owns what

A component holds two kinds of files: the kit, which ha-integration-kit owns and updates, and
everything else, which is the component's.

The line matters because an update replaces the kit. A fix made to a kit file in one component
would be lost on the next update, and the other components would never get it. So kit changes
are made once, in ha-integration-kit, and every component picks them up with
`mise run kit:update`. A kit test catches an edited kit file before that happens.

--8<-- "tools/docs-tasks/kit.md"

<!-- agents -->
- **The kit's files:** `tools/kit/`, `custom_components/<domain>/_kit/`, `tests/kit/`, and
  with a frontend (a panel or cards) `frontend/src/kit/`, `frontend/test/kit/`, `vite.config.ts`
  and `tsconfig.json`.
  Also `.github/workflows/` (add workflows of your own next to them, under other names). Never
  edit them here, and never add files to those folders: `tests/kit/test_kit.py` fails (their
  hashes are in `.kit-lock.json`). A change they need goes into ha-integration-kit; then
  `mise run kit:update`.
- **Rendered from the kit's template and merged on update:** `mise.toml`, `pyproject.toml`,
  `.gitignore`, `.gitattributes`. Small local additions are fine, such as a requirement in the `test` group, a
  `DEV_PORT`, `DEV_TZ` or `PANEL_PATH` of its own, or `[[tool.mypy.overrides]]` with
  `ignore_errors = true` for modules not typed yet (from before the kit; take a module off
  the list once it passes, never add new code to it).
- `ruff.toml` is the component's: it extends the kit's rules (`tools/kit/.ruff.toml`) and
  adds its own, each with a reason.
- `kit.toml` is the component's: the kit [features](features.md) it uses.
- **The integration's own:** everything else. That includes its code, manifest, translations,
  `quality_scale.yaml`, `tests/*.py`, the panel's and cards' own files in `frontend/`, README, CHANGELOG,
  `hacs.json` and the rest of `tools/`. `mise run kit:update` only adds to `manifest.json`
  and `hacs.json` the keys a kit feature needs (dependencies, the zip release). Its tasks are files in `tools/tasks/`, shared code
  for them in `tools/scripts/`, its dev Home Assistant settings in `tools/`.
- `.copier-answers.yml` records the kit version and the answers. Never edit it by hand.
<!-- /agents -->
