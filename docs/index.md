---
title: ha-integration-kit
---

# ha-integration-kit

Most Home Assistant custom integrations do the same handful of things: a panel asks the
integration for data over the WebSocket connection, automations call its actions, it keeps data
of its own that has to survive upgrades and backups, and it is tested, checked and released to
HACS. Home Assistant gives you the building blocks for each, and leaves every integration to
put them together again, slightly differently and with its own mistakes.

**ha-integration-kit** does each of those flows one standard way, the way Home Assistant's core
integrations do them, and keeps that code up to date in every integration that uses it. A fix
made once reaches all of them with `mise run kit:update`.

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
| It is checked, tried and released | [Tasks](tasks.md), [a dev Home Assistant](dev.md), [releases](release.md) |

Smaller pieces (entities refreshed from the database and following renames, dates and texts
in the panel) are under the [backend](backend/utilities.md) and
[frontend](frontend/utilities.md) utilities.

## Try it

```bash
uvx copier==9.19.1 copy gh:MarZab/ha-integration-kit ha-<name>
cd ha-<name>
mise install && mise run setup && mise run check
```

That is a working integration: config flow, diagnostics, system health and, if you want one, a
sidebar panel, passing every check as generated. [Start a component](start.md) explains the
questions copier asks.

## How it fits together

copier writes the kit into the integration: `tools/kit/`, `custom_components/<domain>/_kit/`,
`tests/kit/` and, with a frontend (a panel or cards), `frontend/src/kit/`. The integration owns everything else, and
lists the kit's [features](features.md) it wants in `kit.toml`. [Who owns what](ownership.md)
has the details.

## These docs and coding agents

Every integration that uses the kit gets `tools/kit/AGENTS.md`, the instructions coding agents
read. It is generated from these pages: the short **rules** at the end of a page (the part
between `<!-- agents -->` markers in its source) go into it, with a link back here. Agents that
read the web also get [llms.txt](llms.txt) (an index) and [llms-full.txt](llms-full.txt) (every
page in one file).
