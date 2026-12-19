---
title: Start a component
---

# Start a component

A new component starts as a small integration that already works. It is laid out like every
other component, and an update keeps it that way.

You need three tools:

| Tool | For |
|---|---|
| [mise](https://mise.jdx.dev/) | the other tools, at the versions the kit pins |
| git | the component's history |
| Docker | the dev Home Assistant |

## A new integration

```bash
uvx copier==9.19.1 copy gh:MarZab/ha-integration-kit ha-<name>
cd ha-<name>
git init -b main && mise trust && mise install
mise run setup && mise run check
git add -A && git commit -m "From ha-integration-kit"   # with uv.lock and, with a frontend, package-lock.json
```

To start from a checkout of the kit (a kit change that is not released yet), commit the kit's
changes and give copier the checkout's absolute path:

```bash
uvx copier==9.19.1 copy --vcs-ref HEAD /path/to/ha-integration-kit ha-<name>
```

`.copier-answers.yml` then names that folder (`_src_path`) and commit (`_commit`), and
`mise run kit:update` reads the checkout. With uncommitted kit changes copier records a commit
that exists nowhere, and with a relative path the update cannot find the kit. Once the kit
change is released, set `_src_path` to `gh:MarZab/ha-integration-kit` and `_commit` to the
release's tag.

copier asks these questions, among others:

| Question | What to answer |
|---|---|
| domain | the integration's domain: lowercase letters, digits and underscores |
| name | the integration's name, as Home Assistant shows it |
| owner | your GitHub user name: `manifest.json`'s codeowner, the repository's default URL, the license's copyright line. No default |
| repository | its URL: `manifest.json`'s documentation link (and issue tracker on GitHub) |
| license | MIT (the default), Apache 2.0, or none: no `LICENSE` file, you add your own |
| CI on GitHub | yes, or no CI ([CI](release.md#ci)) |
| GitHub's features | HACS, CodeQL, Dependabot, dependency review, Scorecard; all but Scorecard by default |
| how it is released | `tag`, `github` (a GitHub release), `github-pr` (through a pull request) or `none`; the GitHub ones need GitHub CI: see [Releasing](release.md#releasing) |
| Home Assistant versions | the oldest one the integration supports, and the one its tests run on |
| a sidebar panel | yes when the integration has a page of its own |
| features | the kit's [features](features.md) it uses |
| the dev Home Assistant's port | with the `dev` feature: 8123, or another when something else uses it |

Pick only the features you know you need. Adding one later is one line and an update.

The new integration passes `mise run check` as it is. What it has:

| Part | When |
|---|---|
| a config flow | always |
| [diagnostics](backend/diagnostics.md), secrets redacted | always |
| system health | always |
| a page in the sidebar, with the WebSocket command it calls | with a panel |
| a status card | with cards |

The status card and the panel's `<domain>/info` command are examples. Replace them with your
own, and their tests with them.

`mise run dev:up` and `mise run dev:install` show it in a Home Assistant of its own:

![The new integration in its dev Home Assistant](assets/integration.png)

## An existing integration

Run copier in the integration's repository, without the starter code:

```bash
uvx copier==9.19.1 copy --overwrite -d starter=false gh:MarZab/ha-integration-kit .
```

Commit first: `--overwrite` replaces the files the kit also writes.

| File | What happens |
|---|---|
| the integration's code, `manifest.json`, translations, its tests | kept |
| `README.md`, `CHANGELOG.md`, `AGENTS.md`, `LICENSE`, `hacs.json`, `ruff.toml` | kept when there, written when missing |
| `pyproject.toml`, `mise.toml`, `.gitignore`, `.gitattributes` | replaced: put your own settings back from the diff |
| `.github/workflows/ci.yaml` and the kit's other workflows | replaced; workflows under other names stay |
| `tools/kit/`, `tests/kit/`, `_kit/`, `kit.toml`, the brand icons, `quality_scale.yaml` | added |

Then run `mise run setup` and `mise run check`, and fix what the kit's tests report: they name
each missing translation, pin and manifest key.

## What you change where

| To change | Edit |
|---|---|
| the features, the release mode, CI | `kit.toml`, then `mise run kit:update` |
| the Home Assistant the tests run on, and the oldest supported | `mise run kit:ha -- <version> [--min <version>]` |
| the links, the integration type, the IoT class | `manifest.json`: the kit wrote it once and it is yours |
| the dev Home Assistant's port | `DEV_PORT` in `mise.toml` |

`.copier-answers.yml` is the record of what the last update wrote, not a place to change
anything. `repository` in `kit.toml` is used when the component is made: changing it later does
not rewrite `manifest.json`'s links.

## Updating

A fix in ha-integration-kit reaches every component with an update.

```bash
mise run kit:status     # the kit version, the newest release, edited kit files
mise run kit:update     # the newest release (needs a clean working tree)
mise run kit:update -- --vcs-ref main   # the kit's main branch, or any tag
```

To update:

1. Start from a clean working tree: commit your changes first.
2. Run `mise run kit:update`.
3. Resolve the conflicts. The update leaves them as markers, or as `.rej` files.
4. Run `mise run check`.
5. Commit the result.

When the update says that `package-lock.json` changed, commit it with the rest. CI fails while
`package.json` and `package-lock.json` disagree.

An update also follows `kit.toml`: the features and the [repository settings](release.md#settings)
as they are then. It removes files only in the kit's folders (`tools/kit/`, `tests/kit/`,
`_kit/`). A file elsewhere that the settings no longer choose, such as a workflow, stays with a
warning for you to delete.

<!-- agents -->
- mise installs Python, uv and, with a frontend (a panel or cards), node, at the versions the
  kit pins.
- An existing integration adopts the kit with `copier copy --overwrite -d starter=false`: its code,
  manifest, translations, README, CHANGELOG, `hacs.json` and `ruff.toml` are kept.
- Settings are changed in `kit.toml` (features, release, CI), with `mise run kit:ha` (Home
  Assistant versions), in `manifest.json` (links, type) and in `mise.toml` (`DEV_PORT`).
- `repository` in `kit.toml` is used when the component is made; changing it later does not
  rewrite `manifest.json`.
- `mise run kit:update` needs a clean working tree and leaves conflicts as markers or `.rej` files.
  When it fails midway it puts the tree back as it was.
- The update removes files only in the kit's folders (`tools/kit/`, `tests/kit/`, `_kit/`). A file
  elsewhere that `kit.toml` no longer chooses, such as a workflow, stays with a warning.
- With a frontend, when the kit's `package.json` names new dependencies, the update runs
  `npm install` and says that `package-lock.json` changed.
- `manifest.json` and `hacs.json` are the component's. The update only adds the manifest
  `dependencies` a kit module needs (`DEPENDENCIES` in `tools/kit/scripts/kitlock.py`).
- With a frontend, the `hacs` step and a GitHub release, the update adds `zip_release` and
  `filename` to `hacs.json`: the built files are not in git, so HACS installs the release zip.
- A kit test fails while one of those `manifest.json` or `hacs.json` keys is missing.
<!-- /agents -->
