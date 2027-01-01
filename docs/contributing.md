---
title: Changing the kit
---

# Changing the kit

How to work on ha-integration-kit itself. A component's tasks are in [Tasks](tasks.md).

```bash
mise run setup
mise run lock        # after changing a kit file: rewrites template/.kit-lock.json
mise run docs        # the site into site/, and template/tools/kit/AGENTS.md from docs/
mise run docs:serve  # the site on a local port, rebuilt on every change
mise run lint        # ruff on the kit, and on a generated component (tools/lint_template.py)
mise run docs:screenshots   # docs/assets/*.png from Pantry (tools/screenshots/; Docker)
mise run example:pantry:up      # Pantry, the example (examples/pantry/), in a dev HA on 8131
mise run example:pantry:check   # Pantry generated from the kit as it is, and its check
mise run test        # lock current, rendering, lint of the output, copier update
mise run test:full   # generates a component and runs its setup, check and hassfest
mise run release     # the pending release, and whether it is tagged (CI tags on merge)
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

The kit is released through a pull request, so its tests always pass on CI before it is tagged:

1. Add the `## <version>` section to `CHANGELOG.md` (the version is `ha_version`, or `ha_version`
   and a fourth number), and open a pull request. `mise run release` shows the pending version and
   whether it is already tagged.
2. `ci.yaml` runs on the PR like any other. Review and merge it.
3. On the merge to `main`, [`release.yaml`](https://github.com/MarZab/ha-integration-kit/blob/main/.github/workflows/release.yaml)
   checks the lock and the files generated from Home Assistant's frontend and, if that version
   has no tag yet, tags `v<version>` on the merge commit (`mise run release -- --tag`, which only
   the workflow runs). A job of its own, which runs nothing but git, then makes the tag and pushes it: the only one
   with a token that can write. Nothing
   pushes to `main` by hand.

There is no GitHub release to build — the kit is a template, not an integration. Components pick up
the newest tag with `mise run kit:update`.

## Files generated from Home Assistant

Two scripts read Home Assistant's frontend at `frontend_version`. Run them after changing it.
The docs pages made from it (`docs/frontend/elements.md`, `layout.md`, `text.md`, `icons.md`)
are written by `mise run docs` and are not in git.

| Script | Writes |
|---|---|
| `tools/ha_theme.py` | the theme variables, `frontend/src/kit/ha-theme.ts` |
| `tools/ha_elements.py` | Home Assistant's elements, `frontend/src/kit/ha/` |

Their `--check` fails when the files differ from what Home Assistant's source gives
(`mise run drift`). It runs in the release and weekly (`weekly:drift`), not on pull requests:
it changes when Home Assistant does, not when a pull request does.

## The kit's own CI

The kit runs the CI its components get. `tools/own_ci.py` (part of `mise run lock`) writes
`ci.yaml`, `weekly.yaml`, `codeql.yaml` and `dependency-review.yaml` in `.github/workflows/`
from the template's, and a test fails when they differ. Change a workflow in `template/`, then
`mise run lock`.

| Workflow | Runs |
|---|---|
| `ci.yaml` | every `ci:*` task in `tools/tasks/ci/`, each a job: `ci:lint`, `ci:test`, `ci:test-full` |
| `weekly.yaml` | every `weekly:*` task in `tools/tasks/weekly/`: `weekly:drift`, and `weekly:beta`, a generated component on the newest Home Assistant beta |
| `codeql.yaml` | code scanning of Python, TypeScript and the workflows, on pushes to `main` and weekly |
| `dependency-review.yaml` | fails a push to `main` that adds a vulnerable dependency |

`release.yaml`, `docs.yaml` and `dependabot.yml` are the kit's own. The required checks on
`main` are the job names: `ci:lint`, `ci:test` and `ci:test-full`. The kit runs no Windows job; a component
can turn one on (the `windows` step), and `uv run pytest -m tooling` runs the same tasks here.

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
