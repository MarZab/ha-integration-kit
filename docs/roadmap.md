---
title: Roadmap
---

# Roadmap

What the kit could do, by topic, when a component needs it.

## Config entries

- A migration starter: `VERSION` 2 and a test that opens the old format.
- Reconfigure and reauth flows, subentries included.
- Repair issues with fix flows; a schema upgrade reported as one.
- Removing a device from the UI.

## Automations and Assist

- Actions that target entities (platform entity services).
- Integration triggers and conditions.
- An event on the bus for each change, with the caller's context.
- Assist intents and custom sentences.
- Blueprints, with a test that they load.

## WebSocket and panel

- Subscriptions that push the data, skip unchanged pushes, grouped by query.
- Long jobs that survive a dropped connection.
- TypeScript types from the WebSocket schemas.
- Dashboard strategies, and cards on a Cast receiver (`add_extra_js_url` does not reach it).
- Pre-compressed panel bundles.

## Tests and releases

- Snapshot tests (`snapshot_platform`).
- A coverage gate per component.
- Checking the release zip after upload.
