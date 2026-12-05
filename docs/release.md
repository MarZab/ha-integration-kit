---
title: Releases and CI
---

# Releases and CI

Source: [tools/kit/scripts/release.py][], [.github/workflows/][]

Releasing should be boring: one command, and a version that matches everywhere.

## Releasing

`mise run release` shows the version; `mise run release -- patch` (or a version, minor, major,
beta, rc, final) changes `manifest.json`, commits, tags and pushes after confirmation. The
release workflow then runs CI on the tag, builds `<domain>.zip` (with the built frontend, with
a panel or cards) with read access only, and a separate job that runs nothing else publishes
the GitHub release. A tag that fails CI is never released. Only this task changes the version.

It releases the default branch (origin's, else `main`), and only with everything origin has of
it: a stable release becomes the latest, which HACS installs. A fix for an older version is
released from its own branch with `-- --branch`; the workflow publishes a tag that is not on the
default branch without making it the latest. Never from a detached HEAD.

Extras go in `[tool.kit.release]` in `pyproject.toml`:

```toml
[tool.kit.release]
build = "release:assets"   # a task of the component the release workflow runs
assets = ["dist/*.zip"]    # attached next to <domain>.zip; a missing one fails the release
stamp = [                  # the version written into these, in the release commit
  { path = "worker/src/version.ts", pattern = 'VERSION = "([^"]*)"' },
]
```

--8<-- "tools/docs-tasks/release.md"

## CI

`.github/workflows/ci.yaml` runs `mise run check`, hassfest, the HACS check, the tests on the
oldest Home Assistant `hacs.json` claims, the component's `e2e` task against the dev Home
Assistant when it has one, and a Windows job (`setup`, `mise tasks`, `lint`, `release`, and
the kit files' hashes: `kit:status` and `tests/kit/test_kit.py`). `.gitattributes` keeps text
files LF in every checkout. With a frontend, CI installs exactly `package-lock.json` (`npm ci`)
and fails when it does not match `package.json`.
Actions are pinned by commit, and zizmor audits the workflows in `mise run lint`. With `next_ha`,
a weekly workflow runs the tests on the next stable and beta Home Assistant.

## Home Assistant versions

```bash
mise run kit:ha -- 2027.1.0             # tests and the dev HA on another release
mise run kit:ha -- 2027.1.0 --min 2026.12.0    # and the oldest supported (hacs.json)
mise run kit:ha -- beta --trial         # only run the tests on the newest beta
```

<!-- agents -->
- `mise run release` is the only way the version changes (tag in the same push), from the
  default branch up to date with origin (`-- --branch` for a fix on another branch); extras and
  version stamps are in `[tool.kit.release]` in `pyproject.toml`.
- `mise run kit:ha -- <version> [--min <version>]` moves tests and the dev Home Assistant to
  another release; `-- beta --trial` only runs the tests on the newest beta.
- With a change Home Assistant can see, also run `mise run hassfest`, and `mise run dev:install`
  (plus `mise run dev:panel` with a panel) against the dev Home Assistant.
<!-- /agents -->
