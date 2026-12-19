---
title: Who owns what
---

# Who owns what

A component holds two kinds of files. The kit's files belong to ha-integration-kit, and an
update replaces them. Everything else is the component's.

A fix made to a kit file in one component would be lost on the next update, and the other
components would never get it. So kit changes are made once, in ha-integration-kit. Every
component picks them up with `mise run kit:update`.

## The kit's files

Do not edit these files: a change belongs in the kit. A kit test warns when one changes
(`KitEditedWarning`), so a kit change can be tried in a component before the kit releases it;
make the same change in the kit, and the next `mise run kit:update` brings it back in line
(`mise run kit:status` lists the edited files). The test fails when a kit file is missing, or
when a folder named `kit` or `_kit` holds a file that is not the kit's.

| File or folder | In a component |
|---|---|
| `tools/kit/` | always |
| `custom_components/<domain>/_kit/` | always |
| `tests/kit/` | always |
| `.github/workflows/` | with CI on GitHub (`[ci.github]`) |
| `frontend/src/kit/` | with a panel or cards |
| `frontend/test/kit/` | with a panel or cards |
| `vite.config.ts` | with a panel or cards |
| `tsconfig.json` | with a panel or cards |

Add workflows of your own to `.github/workflows/`, under names the kit does not use.

## Files you share with the kit

These files are rendered from the kit's template, and an update merges the kit's changes into
them. Small local additions are fine:

| File | A local addition |
|---|---|
| `mise.toml` | a `DEV_PORT` of its own |
| `pyproject.toml` | a requirement in the `test` group |

`.gitignore` and `.gitattributes` are merged the same way.

Modules from before the kit that are not typed yet can go in `pyproject.toml`'s
`[[tool.mypy.overrides]]`, with `ignore_errors = true`. Take a module off the list once it
passes, and keep new code out of it.

## The component's files

Everything else is the component's. These files are worth knowing:

| File | What it holds |
|---|---|
| `ruff.toml` | the kit's rules, and the component's own, each with a reason |
| `kit.toml` | the kit's [features](features.md) it uses, and its [repository settings](release.md#settings) |
| `manifest.json`, `hacs.json` | the component's settings. An update only adds the keys a feature needs. |
| `tools/tasks/` | the component's own tasks |
| `.copier-answers.yml` | the kit version and the answers. Only `mise run kit:update` changes it. |

## The kit's tasks

The kit's tasks in a component:

--8<-- "tools/docs-tasks/kit.md"

<!-- agents -->
- The integration uses the kit's shared code, listed on the kit's pages, instead of code of its
  own.
- The kit's files: `tools/kit/`, `custom_components/<domain>/_kit/`, `tests/kit/`, the kit's
  workflows in `.github/workflows/`, and their hashes in `.kit-lock.json`.
- With a frontend (a panel or cards), the kit's files also include `frontend/src/kit/`,
  `frontend/test/kit/`, `vite.config.ts` and `tsconfig.json`.
- A kit file is not changed in the component: the change goes into ha-integration-kit, then
  `mise run kit:update` brings it.
- `tests/kit/test_kit.py` warns about an edited kit file, fails on a missing one, and fails on a
  file of the component's own in a `kit` or `_kit` folder.
- The component's own workflows sit next to the kit's in `.github/workflows/`, under other names.
- `mise.toml`, `pyproject.toml`, `.gitignore` and `.gitattributes` are the kit's, merged on update;
  small additions are fine (a `test` requirement, a `DEV_PORT`, `DEV_TZ` or `PANEL_PATH`).
- `[[tool.mypy.overrides]]` with `ignore_errors = true` lists modules from before the kit that are
  not typed yet. A module comes off the list once it passes, and no new code goes in one.
- `ruff.toml` is the component's: it extends the kit's rules (`tools/kit/.ruff.toml`) and adds its
  own, each with a reason.
- `kit.toml` is the component's: the [features](features.md) it uses and the repository settings
  (`repository`, `release`, `[ci]`, `[ci.github]`).
- Everything else is the integration's own: its code, manifest, translations, `quality_scale.yaml`,
  `tests/*.py`, its own files in `frontend/`, README, CHANGELOG, `hacs.json`, the rest of `tools/`.
- `.copier-answers.yml` records the kit version and the answers. Only `mise run kit:update` changes
  it; it is not edited by hand.
<!-- /agents -->
