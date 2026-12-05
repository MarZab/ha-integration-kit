---
title: Releases and CI
---

# Releases and CI

Source: [tools/kit/scripts/release.py][], [.github/workflows/][]

Releasing should be boring: one command, and a version that matches everywhere.

## Releasing

`mise run release` shows the version. Pass what to release after `--`:

```bash
mise run release -- patch
```

| Target | What it releases |
|---|---|
| a version, such as `1.2.0` | that version |
| `patch`, `minor`, `major` | the next version of that part |
| `beta`, `rc` | a pre-release in Home Assistant's style, such as `1.2.0b1` |
| `final` | the stable version of the current pre-release |

After you confirm, the task changes `manifest.json`, commits, tags and pushes. Only this task
changes the version.

The release workflow then takes over:

1. It runs CI on the tag. A tag that fails CI is never released.
2. It builds `<domain>.zip`, with read access only. With a panel or cards, the zip holds the built
   frontend.
3. A separate job that runs nothing else publishes the GitHub release.

It releases the default branch, and only with everything origin has of it. A stable release
becomes the latest, which HACS installs.

A fix for an older version is released from its own branch:

```bash
mise run release -- patch --branch
```

The workflow publishes that tag without making it the latest.

### Extras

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

`.github/workflows/ci.yaml` runs these jobs:

| Job | What it checks |
|---|---|
| `mise run check` | lint, types and tests |
| hassfest | Home Assistant's own validation of an integration |
| the HACS check | HACS's validation of the repository |
| the oldest Home Assistant | the tests on the oldest release `hacs.json` claims |
| `e2e` | the component's `e2e` task against the dev Home Assistant, when it has one |

With a frontend, CI installs exactly `package-lock.json` with `npm ci`. It fails when the lock
does not match `package.json`.

With `next_ha`, a weekly workflow runs the tests on the next stable and beta Home Assistant.

## Home Assistant versions

`mise run kit:ha` moves the tests and the dev Home Assistant to another release:

```bash
mise run kit:ha -- 2027.1.0             # tests and the dev HA on another release
mise run kit:ha -- 2027.1.0 --min 2026.12.0    # and the oldest supported (hacs.json)
mise run kit:ha -- beta --trial         # only run the tests on the newest beta
```

## Going back a release

A user may go back to an older release. The older code then reads what the newer one wrote, so
a change older code would misread raises the version of what it changes:

| Data | Version |
|---|---|
| a config entry | the config flow's `VERSION` |
| a [versioned Store](backend/store.md) in `.storage/` | its `VERSION` and `MINOR_VERSION` |
| a [database](backend/database.md) | `SCHEMA_VERSION` |

Home Assistant refuses a newer major version, so the older code fails clearly instead of
misreading. A minor version is for a change older code can still read.

<!-- agents -->
- Data written by a newer version is never read by an older one.
- Home Assistant refuses a config entry with a newer major `VERSION`, and `Store` data with a
  newer major version. Minor versions are for changes older code can read.
- `VERSION` or the schema version goes up with every change older code would misread, and a test
  opens the previous format.
- `mise run release` is the only way the version changes. It changes `manifest.json`, commits,
  tags and pushes the tag in the same push, after confirmation.
- Pre-releases use Home Assistant's style (`1.2.0b1`, `1.2.0rc1`). From a stable version, `beta`
  and `rc` start one of the next minor version.
- A release is made from the default branch (origin's, else `main`), up to date with origin.
  `-- --branch` releases a fix from another branch, and that tag is not made the latest.
- A detached HEAD is never released.
- The release workflow runs CI on the tag, builds `<domain>.zip` with read access only, and
  publishes the GitHub release in a separate job that runs nothing else.
- Extras and version stamps are in `[tool.kit.release]` in `pyproject.toml`.
- There is no Windows job: Home Assistant's test dependencies do not all build on Windows. The
  kit's own CI runs a generated component's tasks there (setup, `mise tasks`, lint, release,
  `kit:status`).
- `.gitattributes` keeps text files LF in every checkout.
- Actions are pinned by commit, except hassfest and the HACS action, which follow their
  branches. zizmor audits the workflows in `mise run lint`.
- `mise run kit:ha -- <version> [--min <version>]` moves tests and the dev Home Assistant to
  another release; `-- beta --trial` only runs the tests on the newest beta.
- A change Home Assistant can see is also checked with `mise run hassfest`, and with
  `mise run dev:install` (plus `mise run dev:panel` with a panel) against the dev Home Assistant.
<!-- /agents -->
