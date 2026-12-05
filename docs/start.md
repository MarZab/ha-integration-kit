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
git add -A && git commit -m "From ha-integration-kit"   # with uv.lock, which setup writes
```

copier asks these questions, among others:

| Question | What to answer |
|---|---|
| domain | the integration's domain: lowercase letters, digits and underscores |
| name | the integration's name, as Home Assistant shows it |
| GitHub repository | `owner/name` |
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

<!-- agents -->
- mise installs Python, uv and, with a frontend (a panel or cards), node, at the versions the
  kit pins.
- `.copier-answers.yml` records the kit version and the answers.
- Only `mise run kit:update` changes `.copier-answers.yml`. It is not edited by hand.
- A change the kit needs is made in the ha-integration-kit repository.
- `mise run kit:update` brings kit changes into the component.
- Kit files are not patched in the component.
- `mise run kit:update` merges the kit's changes into a clean working tree, and leaves conflicts
  as markers or `.rej` files.
- The update adds the files of the features `kit.toml` lists.
- The update warns about kit files the component does not use.
- With a frontend, when the kit's `package.json` names new dependencies, the update runs
  `npm install` and says that `package-lock.json` changed.
- CI installs only what `package-lock.json` says (`npm ci`), and fails when `package.json` and
  `package-lock.json` disagree.
- `manifest.json` and `hacs.json` are the component's, written once by copier.
- A feature added later may need dependencies in the manifest; `mise run kit:update` adds them.
- With a frontend, `hacs.json` needs `zip_release` and `filename`: the built files are not in
  git.
- The update adds those keys and leaves the rest of `manifest.json` and `hacs.json` alone.
- A kit test fails while one of those keys is missing.
<!-- /agents -->
