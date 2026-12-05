---
title: Changing the kit
---

# Changing the kit

How to work on ha-integration-kit itself. A component's tasks are in [Tasks](tasks.md).

```bash
mise run setup
mise run lock        # after changing a kit file: rewrites template/.kit-lock.json
mise run docs        # the site into site/, and template/tools/kit/AGENTS.md from docs/
mise run docs:screenshots   # docs/assets/*.png from Pantry (tools/screenshots/; Docker)
mise run example:pantry:up      # Pantry, the example (examples/pantry/), in a dev HA on 8131
mise run example:pantry:check   # Pantry generated from the kit as it is, and its check
mise run test        # lock current, rendering, lint of the output, copier update
mise run test:full   # generates a component and runs its setup, check and hassfest
mise run release     # tag the newest CHANGELOG.md version, push main and the tag
```

## Versions

Versions follow Home Assistant. `ha_version` in `copier.yml` is the Home Assistant version the
kit is built for.

| Tag | What it is |
|---|---|
| `v2026.12.0` | the release for Home Assistant 2026.12.0 |
| `v2026.12.0.1` | a kit change before the next Home Assistant release |

Each version has a section in `CHANGELOG.md`. A test checks that the newest one matches
`ha_version`.

## Releasing

`mise run release` releases the newest version in `CHANGELOG.md`. With `-- --dry-run` it
changes nothing. It does this in order:

1. Checks that it runs on `main`, with a clean tree.
2. Checks that the lock is current.
3. Checks the files generated from Home Assistant's frontend.
4. Runs the tests.
5. Asks you to confirm.
6. Tags `v<version>`, and pushes `main` and the tag.

Components pick up the newest tag with `mise run kit:update`.

## Files generated from Home Assistant

Two scripts read Home Assistant's frontend at `frontend_version`. Run them after changing it.

| Script | Writes |
|---|---|
| `tools/ha_theme.py` | the theme variables, `frontend/src/kit/ha-theme.ts` |
| `tools/ha_elements.py` | Home Assistant's elements, `frontend/src/kit/ha/` |

Their `--check` fails when the files differ from what Home Assistant's source gives. It runs in
the release, and weekly in CI. The weekly run is `.github/workflows/drift.yaml`, which you can
also start by hand.

## Docs

The docs are in `docs/`. A push to `main` that changes them deploys them to GitHub Pages,
release or not. The workflow is `.github/workflows/docs.yaml`.

A feature page has its parts in this order:

| Part | What it holds |
|---|---|
| The pitch | two or three sentences: what the part gives you |
| Pictures | screenshots of what people see |
| When to use it | a `!!! when` box: *Use it* and *Not for* |
| The page | one `##` section per thing the reader does, starting with the smallest example |
| Trying it | the task that shows it working, and where its tests start |
| Implementation details | the `<!-- agents -->` block |

How it is written:

| Write | Not |
|---|---|
| only what the reader writes, runs or decides | what the starter does or how the kit works: that is implementation details |
| a table, one row per thing | a list inside a sentence |
| one idea per sentence, *you*, the present tense | semicolons, "the developer", "will be" |
| code included from `examples/pantry` with `--8<--` markers | code copied into the page |
| screenshots from `mise run docs:screenshots`, alt text saying what they show | pictures made by hand |
| implementation details as facts, one per bullet | orders to the reader |
| `!!! warning` for what loses data or breaks a release | warnings for anything else |

`mise run example:pantry:check` checks the included code. Screenshots are small on the page and
open at full size on a click; pictures that belong together take `{ .shot }`.

The implementation details become `template/tools/kit/AGENTS.md`, the instructions every
component gets. Change the page, then run `mise run docs`. A test fails while the two differ.
The Elements, Layout, Text and Icons pages are written by `tools/webawesome_docs.py`.

## The kit's `.venv`

`mise.toml` points uv at `.venv`, unless `UV_PROJECT_ENVIRONMENT` is set already. A sandbox that
shares the folder with your machine sets its own. Components do the same, see [Tasks](tasks.md).

## Pins

| Pin | Where |
|---|---|
| uv | `template/mise.toml.jinja` |
| copier, for the kit's tests | `pyproject.toml` |
| copier, for `mise run kit:update` | `COPIER_VERSION` in `template/tools/kit/scripts/kit.py` |
| copier, in the copy command | `README.md` and `copier.yml` |

A test keeps the copier pins equal.
