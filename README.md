# ha-component-kit

Standard Home Assistant flows for custom integrations (WebSocket commands, actions, a database
with schema upgrades and safe backups, a panel in Lit and TypeScript, tests, a dev Home Assistant
in Docker and releases), done the way core integrations do them and kept up to date in every
integration that uses it. A [copier](https://copier.readthedocs.io/) template brings it in.

**Documentation: https://marzab.github.io/ha-component-kit/** (source in `docs/`).

```bash
uvx copier==9.19.1 copy gh:MarZab/ha-component-kit ha-<name>
```

Then `mise install && mise run setup && mise run check` in the new folder. Adopting an existing
integration, the features (`kit.toml`), updating and everything else are in the documentation.

## Changing the kit

Tool versions are pinned: uv in `template/mise.toml.jinja` (as in the homeassistant repo). The
copier version is pinned in three places that a test keeps equal: `pyproject.toml` (the
kit's tests), `template/tools/kit/scripts/kit.py` (`COPIER_VERSION`) and the copy command
above.


```bash
mise run setup
mise run lock        # after changing a kit file: rewrites template/.kit-lock.json
mise run docs        # the site into site/, and template/tools/kit/AGENTS.md from docs/
mise run docs:screenshots   # docs/assets/*.png from Pantry (tools/screenshots/; Docker)
mise run test        # lock current, rendering, lint of the output, copier update
mise run test:full   # generates a component and runs its setup, check and hassfest
mise run release     # tag the newest CHANGELOG.md version, push main and the tag
```

Versions follow Home Assistant: a release is tagged with the Home Assistant version it is built
for (`ha_version` in `copier.yml`: `v2026.12.0`), and kit changes before the next Home Assistant
release add a fourth number (`v2026.12.0.1`). Each has a section in `CHANGELOG.md` (a test checks
the newest matches `ha_version`). `mise run release` checks it all (main, a clean tree, the
lock, the tests), tags `v<version>` and pushes `main` and the tag after confirmation
(`-- --dry-run` changes nothing); components pick up the newest tag with `mise run kit:update`.
The docs deploy on any push to `main` that changes them (`.github/workflows/docs.yaml`), release or not.

The documentation is in `docs/` (built by `mise run docs`, published to GitHub Pages by
`.github/workflows/docs.yaml`). The agent instructions components get,
`template/tools/kit/AGENTS.md`, are generated from the pages' rules: change the page, then
`mise run docs` (a test fails when they differ).
