---
title: Start a component
---

# Start a component

A new component starts with the same layout, the same tasks and the same checks as every other
component.

You need [mise](https://mise.jdx.dev/) (it installs Python, uv and, with a panel or cards, node at the
versions the kit pins) and git. Docker, for the dev Home Assistant.

## A new integration

```bash
uvx copier==9.19.1 copy gh:MarZab/ha-integration-kit ha-<name>
cd ha-<name>
git init -b main && mise trust && mise install
mise run setup && mise run check
git add -A && git commit -m "From ha-integration-kit"   # with uv.lock, which setup writes
```

copier asks for the domain, the name, the GitHub repository, the Home Assistant versions, whether
there is a sidebar panel, and the [features](features.md). Pick only what you know you need;
adding a feature later is one line and an update.

What you get is a small integration that already works: a config flow, diagnostics, system
health and, with a panel, a page and the WebSocket command it calls (with cards, a status
card). It passes `mise run check`
as it is. `mise run dev:up` and `mise run dev:install` show it in a Home Assistant of its own:

![The new integration in its dev Home Assistant](assets/integration.png)

## Updating

The kit keeps improving: a fix in ha-integration-kit reaches every component with an update.
Its versions follow Home Assistant: `2026.12.0` is the kit for Home Assistant 2026.12.0 (the
version new components start on), and `2026.12.0.1` a kit change before the next Home
Assistant release.

```bash
mise run kit:status     # the kit version, the newest release, edited kit files
mise run kit:update     # the newest release (needs a clean working tree)
mise run kit:update -- --vcs-ref main   # the kit's main branch, or any tag
```

The update merges the kit's changes into a clean tree; conflicts are left as markers (or
`.rej` files). It adds the features `kit.toml` asks for, and warns about kit files the component
does not use. Commit the result after `mise run check`. With a frontend (a panel or cards),
when the kit's `package.json` names new dependencies, the update runs `npm install` and says
that `package-lock.json` changed: commit it with the rest. CI installs only what the lock
says (`npm ci`) and fails when `package.json` and `package-lock.json` disagree.

`manifest.json` and `hacs.json` are the component's, written once; a feature added later needs
things in them (`http` and `frontend` in the manifest's dependencies; with a frontend,
`hacs.json`'s `zip_release` and `filename`, since the built files are not in git). The update
adds those keys and leaves the rest of the files alone; a kit test fails while one is missing.

<!-- agents -->
- Never edit `.copier-answers.yml` by hand; `mise run kit:update` changes it.
- A change the kit needs goes into the ha-integration-kit repository, then `mise run kit:update`
  here; never patch kit files in the component.
<!-- /agents -->
