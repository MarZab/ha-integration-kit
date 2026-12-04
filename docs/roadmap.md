---
title: Roadmap
---

# Roadmap

What the kit will do next, what it could do later, and what it will not do. One line each; the
reason is the part after the colon.

## Next up

- **A config entry migration starter**: the pattern for a config entry's `VERSION` 2, and a
  test that opens the old format.

## Maybe later

Worth doing when an integration made from the kit needs it; not before.

- Repair issues with fix flows, and a schema upgrade reported as one.
- Reconfigure and reauth flows: for a component with credentials or a host to change.
- Removing a device from the UI: for components with devices.
- Actions that target entities (platform entity services).
- Integration triggers and conditions (`trigger.py`, `condition.py`).
- Assist intents and custom sentences: tools already reach every conversation agent.
- Events on the bus for each change, with the caller's context: for automations to hook into.
- Subscriptions that send the data itself (and skip a push equal to the last), grouped by query.
- Long WebSocket jobs that survive a dropped connection.
- TypeScript types generated from the WebSocket schemas.
- Dashboard cards: registering the Lovelace resource and strategies.
- Shipping blueprints, with a test that they load.
- Snapshot tests (`snapshot_platform`), and tests in a non-UTC time zone.
- A coverage gate, per component.
- Pre-compressed panel bundles.
- Checking a release's uploaded zip after upload.
- Issue forms and a PR template: when outside users file issues.

## Decided against

- Devcontainers: the dev Home Assistant in Docker does more.
- pre-commit hooks: `mise run check` is the one entry point.
- release-please, semantic-release and the like: releasing from `CHANGELOG.md` is simpler.
- Translation platforms and machine translation: we translate by hand.
- Shims for older Home Assistant versions: components follow recent releases.
- A minimum Home Assistant check in `async_setup`: `hacs.json` and HACS do it.
- Generating `services.yaml` or strings from code: hassfest and the kit tests catch drift.
- An LLM API of the integration's own: tools added to Assist reach every agent.
- REST views for panel data: WebSocket; REST only for downloads and uploads.
- Removing the integration's data file with the entry: no data loss.
- CodeQL, OpenSSF scorecard and similar: little code, few dependencies; GitHub's secret
  scanning stays on.
- CODEOWNERS, stale bots, label sync: one owner.
- Signed releases: not needed yet.
