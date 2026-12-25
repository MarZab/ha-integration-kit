---
title: Releases and CI
---

# Releases and CI

Source: [tools/kit/scripts/release.py][], [.github/workflows/][], [kit.toml.jinja][]

## Settings

In `kit.toml`:

```toml
repository = "https://github.com/example/ha-pantry"  # manifest.json's links only
release = "github-pr"                                 # tag | github | github-pr | none

[ci]
checks = ["check", "oldest-ha", "hassfest"]          # the kit's ci:* tasks
weekly = ["stable", "beta"]                          # the kit's weekly:* tasks

[ci.github]                                           # no block: no CI, no .github/
steps = ["hacs", "codeql", "dependabot", "dependency_review"]
pull_request = []           # of "hacs", "codeql", "dependency_review": on pull requests too
```

Change one, then run `mise run kit:update` ([Updating](start.md#updating)): tasks and
workflows follow what the last update wrote.

Extra files of a release, and other files that carry the version, are named in
`pyproject.toml`:

```toml
[tool.kit.release]
build = "release:assets"   # a task the release workflow runs
assets = ["dist/*.zip"]    # attached next to <domain>.zip; a missing one fails the release
stamp = [                  # the version written into these, in the release commit
  { path = "custom_components/pantry/const.py", pattern = 'VERSION = "([^"]*)"' },
]
```

## Releasing

1. Add a `## X.Y.Z` section to `CHANGELOG.md`; it may stay uncommitted.
2. `mise run release X.Y.Z` writes the version into `manifest.json` and the [stamps](#settings),
   commits `Release vX.Y.Z`, then:

| `release` | Then | Published |
|---|---|---|
| `tag` | tags; pushes the branch and the tag | nothing: the tag is the release |
| `github` | the same | a GitHub release, after CI on the tag |
| `github-pr` | pushes `release-X.Y.Z` and prints its pull request link; [the merge](#through-a-pull-request) tags | a GitHub release, after the pull request's checks |
| `none` | no `release` task | — |

`github` and `github-pr` need `[ci.github]`. With `tag` and `github`, a refused push undoes the
commit and the tag and keeps the `CHANGELOG.md` edit. With `github-pr`, the branch and its commit
stay here: push the branch again.

How versions are numbered is up to you: the task takes any version newer than the current one, with
three or four numbers. Pre-releases are in Home Assistant's style (`1.2.0b1`, `1.2.0rc1`). A new
component is at 0.1.0 and not released yet: `mise run release 0.1.0` releases it.

`--dry-run` prints what would happen and changes nothing.
Options: `--dry-run`, `--yes` (needed without a terminal), `--branch`. `mise run release` alone shows the version.

It refuses, changing nothing, when:

- the branch is not the default one, or is behind origin;
- HEAD is detached;
- anything but `CHANGELOG.md` has changes;
- `CHANGELOG.md` has no `## X.Y.Z` section;
- the tag exists, or (`github-pr`) the branch `release-X.Y.Z` exists, here or on origin;
- a stamp's pattern does not match exactly once;
- origin cannot be reached.

### Through a pull request

On each push to `main`, `release-on-merge.yaml` tags the merge commit when the push brought the
release task's commit (`Release vX.Y.Z`), the tag is new and `CHANGELOG.md` has its section.
A new component's first push and a version changed by hand tag nothing.
The job that tags can only read; a job that runs nothing but git pushes the tag.
It then calls `release.yaml` in the same run, because a tag pushed with `GITHUB_TOKEN` starts
no workflow.

!!! warning "Protect `main`"
    Require a pull request, the [CI checks](#ci), and the branch up to date before merging.
    The merge publishes without running CI again, so these checks are the only gate.

### The release workflow

`release.yaml` does three things:

1. runs CI on a tag pushed by hand (`github`, `--branch`). After a merged release pull request
   it does not: that pull request's checks were the gate, and `ci.yaml` runs on `main` besides;
2. with a frontend, builds `<domain>.zip` with read access only (HACS installs it:
   `zip_release`);
3. publishes the GitHub release, with the `CHANGELOG.md` section as its text, in a job of its
   own.

Without a frontend nothing is built, and HACS installs the files at the tag. A tag that is not
on the default branch is not made the latest.

--8<-- "tools/docs-tasks/release.md"

## CI

With `[ci.github]`, two workflows run tasks:

| Workflow | When | Runs |
|---|---|---|
| `ci.yaml` | pushes to `main`, pull requests, and a release tag when `release.yaml` calls it | every `ci:*` task |
| `weekly.yaml` | weekly | every `weekly:*` task |

Each task is a job of its own, named as the task, run after `mise run setup -- --locked`. When
one fails, it prints the dev Home Assistant's log (with the `dev` feature).

The kit's tasks are chosen by `[ci]`, all of them by default:

| Setting | Task | Runs |
|---|---|---|
| `checks`: `check` | `ci:check` | `mise run check` |
| `checks`: `oldest-ha` | `ci:oldest-ha` | the tests on the oldest Home Assistant supported: `hacs.json`'s, or copier's answer without one |
| `checks`: `hassfest` | `ci:hassfest` | `mise run hassfest` |
| `weekly`: `stable`, `beta` | `weekly:stable`, `weekly:beta` | the tests, and hassfest when `checks` has it, on the newest Home Assistant release and beta |

A push is checked with the Home Assistant your tests run on, so a new release never fails a change
it has nothing to do with. What a newer one breaks shows in the weekly run: fix it when you move,
with [`kit:ha`](testing.md#home-assistant-versions).

Add your own checks as tasks in `tools/tasks/ci/` or `tools/tasks/weekly/`, such as
`tools/tasks/ci/e2e` running `mise run dev:up` and `mise run e2e`. `mise run --jobs 1 "ci:*"`
runs them all locally, one after the other: `ci:oldest-ha` changes `pyproject.toml` and `uv.lock`
while it runs.

`steps` turns on GitHub's own features, each one on its own:

| Step | What it does |
|---|---|
| `hacs` | `hacs.json`, and HACS's validation (check `hacs`) |
| `codeql` | code scanning of Python, TypeScript (with a frontend) and the workflows. A private repository needs GitHub Code Security for it |
| `dependabot` | security updates only; the kit pins versions |
| `dependency_review` | a push to `main` that adds a vulnerable dependency fails. Needs the repository's dependency graph: without it the check fails with "Forbidden" |
| `scorecard` | OpenSSF Scorecard. Off by default: it grades review habits a one-person repository cannot meet |
| `windows` | setup, the task list, lint and `kit:status` on Windows (check `windows`), for a component whose contributors work there. Off by default. Not the tests: Home Assistant's test dependencies do not all build on Windows |

The dependency graph is a repository setting on GitHub: Settings > Advanced Security >
Dependency graph. It is on for most public repositories; a private one, or one where it was
turned off, needs it enabled, or `dependency_review` taken out of `steps`.

A pull request runs every `ci:*` task and nothing else. HACS's validation, CodeQL and the
dependency review run on pushes to `main` (CodeQL weekly too, HACS's validation before a
release from a tag pushed by hand), so a pull request does not wait for them: they rarely fail
because of one. `pull_request = ["hacs", "codeql", "dependency_review"]` puts any of them back
on pull requests.

For `dependabot`, turn on Dependabot alerts and security updates under **Settings > Security**.
zizmor audits every workflow in `mise run lint`.

## Saved data and older versions

A user can install an older version of the integration over a newer one, for example after a
bad update. The older code then finds data the newer version saved. Each kind of saved data has
a version number, so the older code can tell:

| Data | Its version | Older code that finds a newer version |
|---|---|---|
| a config entry | the config flow's `VERSION` | Home Assistant does not set the entry up |
| a [versioned Store](backend/store.md) | `VERSION` (major), `MINOR_VERSION` | a newer major: the integration does not start; a newer minor: it loads |
| a [database](backend/database.md) | `SCHEMA_VERSION` | the integration does not start; the file is untouched |

When a release changes saved data:

- raise the major version when older code would misread the new data: a renamed, moved or
  removed field;
- raise only the Store's minor version when older code can still read it: an added key;
- add a test that opens data in the previous format.

<!-- agents -->
- Repository settings are in `kit.toml`: `repository` (links only), `release`, `[ci]` with
  `checks` and `weekly`, and `[ci.github]` with `steps` and `pull_request`. Change one, then run `mise run kit:update`.
- `steps`: `hacs`, `codeql`, `dependabot` (security updates only), `dependency_review`,
  `scorecard`, `windows` (the last two off by default). `hacs`, `codeql` and
  `dependency_review` run on pushes to `main`, and on pull requests only when `pull_request`
  names them.
- `mise run release <version>` is the only way the version changes. It starts on the default
  branch, up to date with origin, and needs the `## X.Y.Z` section in `CHANGELOG.md`.
- `release`:
  - `tag` and `github` push the commit and the tag;
  - `github-pr` pushes `release-X.Y.Z`, and `release-on-merge.yaml` tags on the merge
    and calls `release.yaml`;
  - `none` has no release task.
  - `github` and `github-pr` need `[ci.github]`.
- `release.yaml` runs CI on a tag pushed by hand (not after a merged release pull request, whose
  checks are the gate), builds `<domain>.zip` only with a frontend, and publishes
  in a job of its own.
- `--branch` releases a fix from another branch; it is not made the latest.
- Extras and stamps go in `[tool.kit.release]` in `pyproject.toml`.
- CI runs each `ci:*` task (weekly: `weekly:*`) as a job: the kit's, chosen by `[ci]`, and the
  component's in `tools/tasks/ci/` and `tools/tasks/weekly/`. A new check is a task, not a workflow.
- Actions are pinned by commit, except the HACS action. zizmor audits the workflows.
- The `windows` step runs the tasks on Windows, never the tests: Home Assistant's test
  dependencies do not all build there.
- Data written by a newer version is never misread by an older one: a change it would misread
  raises the major `VERSION` or `SCHEMA_VERSION`, and a test opens the previous format.
<!-- /agents -->
