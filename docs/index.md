---
title: ha-integration-kit
---

# ha-integration-kit

Most Home Assistant custom integrations do the same handful of things. Home Assistant gives you
the building blocks for each, and leaves every integration to put them together again, slightly
differently and with its own mistakes. **ha-integration-kit** does each of them one standard
way, the way Home Assistant's core integrations do.

![A panel built with the kit: Home Assistant's own select and buttons](assets/panel.png)

## The flows

| Flow | The kit's part |
|---|---|
| The panel asks the integration for data, and gets live updates | [WebSocket commands](backend/websocket.md) |
| Automations, scripts and other apps call the integration | [Actions](backend/actions.md) |
| The integration keeps data of its own | [A database](backend/database.md), with schema upgrades and safe backups |
| Its things belong to different people | [Grants](backend/grants.md) |
| People ask a voice assistant about its data | [Assist tools](backend/assist.md) |
| It has a page of its own in the sidebar | [The panel](frontend/panel.md), in Lit and TypeScript |
| People want its data on their dashboards | [Cards](frontend/cards.md), in Lit and TypeScript |
| Files, pictures or devices need plain HTTP | [HTTP views](backend/http.md) |
| It is deleted, and must leave no clutter but keep people's records | [Cleanup on delete](backend/utilities.md#when-the-integration-is-deleted) |
| It is checked | [Tasks](tasks.md) |
| It is tried before a release | [A dev Home Assistant](dev.md) |
| It is released | [Releases and CI](release.md) |

Sheets, swipes and the keyboard are on [Phones](frontend/phones.md). Smaller pieces are on the
utility pages of the [backend](backend/utilities.md) and the [frontend](frontend/utilities.md).

## Try it

```bash
uvx copier==9.19.1 copy gh:MarZab/ha-integration-kit ha-<name>
cd ha-<name>
mise install && mise run setup && mise run check
```

That is a working integration, and it passes every check as it is generated.
[Start a component](start.md) explains the questions copier asks.

## How it fits together

copier writes the kit's files into the integration. The integration owns everything else, and
lists the kit's [features](features.md) it wants in `kit.toml`. [Who owns what](ownership.md)
lists the kit's files.

The kit keeps its code up to date in every integration that uses it. A fix made once in the
kit reaches all of them with `mise run kit:update`.

## These docs and coding agents

Each page ends with its implementation details, in a closed bar. Every integration that uses
the kit gets them in `tools/kit/AGENTS.md`, the instructions coding agents read, each with a
link back here. Agents that read the web have two more files:

| File | What it holds |
|---|---|
| [llms.txt](llms.txt) | an index of these pages |
| [llms-full.txt](llms-full.txt) | every page in one file |
