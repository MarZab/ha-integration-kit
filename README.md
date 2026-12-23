# ha-integration-kit

[![ci](https://github.com/MarZab/ha-integration-kit/actions/workflows/ci.yaml/badge.svg)](https://github.com/MarZab/ha-integration-kit/actions/workflows/ci.yaml)
[![docs](https://github.com/MarZab/ha-integration-kit/actions/workflows/docs.yaml/badge.svg)](https://marzab.github.io/ha-integration-kit/)
[![release](https://img.shields.io/github/v/tag/MarZab/ha-integration-kit?label=release)](CHANGELOG.md)

**A modern base for Home Assistant Components**

ha-integration-kit gives a custom integration the parts almost every one of them needs, each
done one standard way: WebSocket commands for its panel, actions for automations, a database
with schema upgrades and safe backups, a sidebar panel in Lit and TypeScript, tests, local
development in Docker, and releases to HACS. It is a [copier](https://copier.readthedocs.io/)
template, so the code lives in your repository, and one command brings every later fix in.

## Getting started

You need [mise](https://mise.jdx.dev/) and git, and Docker for the dev Home Assistant.

```bash
uvx copier==9.19.1 copy gh:MarZab/ha-integration-kit <name>
```

**[Read the documentation](https://marzab.github.io/ha-integration-kit/)**: [start a
component](https://marzab.github.io/ha-integration-kit/start/), the
[features](https://marzab.github.io/ha-integration-kit/features/) and [the
tasks](https://marzab.github.io/ha-integration-kit/tasks/).

## Why

Home Assistant gives you the building blocks, and leaves every custom integration to put them
together again: registering WebSocket commands with the right permissions, serving and
registering a panel, upgrading a database without losing anyone's data, wiring tests to the
same Home Assistant you run, releasing a zip HACS accepts. Each integration does it slightly
differently, with its own mistakes, and fixes them alone.

The kit does each of those once, the way Home Assistant's core integrations do it, tests it,
and keeps it current. A fix made in the kit reaches every integration with `kit:update`.

## What it focuses on

- **Core's way, not a framework.** Plain Home Assistant code: `config_entries`,
  `websocket_api`, `ServiceValidationError` with translations, Home Assistant's own `ha-*`
  elements in the panel. Nothing to learn that core doesn't use.
- **Recent Home Assistant.** A kit release is the Home Assistant release it is built for
  (`v2026.12.3`); tests and the dev Home Assistant run on it, and CI can try the next one too. No shims
  for old versions.
- **Your code stays yours.** The kit owns its own folders (`_kit/`, `tools/kit/`, `tests/kit/`);
  everything else belongs to the integration, and `kit.toml` lists the features it uses.
- **One entry point.** `mise run check` runs lint, types and tests, and CI runs it as one of its `ci:*` tasks; every task is a mise task.
- **Agent-ready.** Every integration gets `tools/kit/AGENTS.md`, generated from these docs, and
  the site publishes [llms.txt](https://marzab.github.io/ha-integration-kit/llms.txt).

## Maintainer

Made and maintained by Marko Zabreznik ([@MarZab](https://github.com/MarZab)). Issues and pull requests go to
[GitHub](https://github.com/MarZab/ha-integration-kit).

## Changing the kit

Working on the kit itself (its tasks, tests, releases and docs):
[Changing the kit](https://marzab.github.io/ha-integration-kit/contributing/).

## License

[MIT](LICENSE). Components made from the kit get a license of their own, in their owner's name: MIT unless they choose Apache 2.0 or none.
