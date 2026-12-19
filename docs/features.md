---
title: Features
---

# Features

Not every integration needs a database, and code you do not use is code you still have to read.
So the kit comes in parts, called features. Each component lists the ones it uses in `kit.toml`
at its root:

```toml
features = ["database", "dev", "panel"]
```

copier asks about the panel on its own, and `kit.toml` lists it with the others. `kit.toml` also
holds the [repository settings](release.md#settings).

| Feature | What it gives you | Take it when |
|---|---|---|
| `panel` | [A sidebar panel](frontend/panel.md) in Lit + TypeScript, with Home Assistant's controls | the integration has a page of its own |
| `websocket` | [WebSocket commands](backend/websocket.md) and subscriptions, typed, with grants | a panel or card asks the integration for something; the panel brings it |
| `actions` | [Actions](backend/actions.md) with fields and responses, typed, with grants | automations should be able to call the integration |
| `cards` | [Dashboard cards](frontend/cards.md) in Lit + TypeScript, with Home Assistant's card editor | people want its data on their dashboards |
| `database` | [An SQLite file](backend/database.md) with schema upgrades and safe backups | it keeps data of its own that grows |
| `entities` | [Entities](backend/utilities.md#entities) that refresh when the integration's data changes, and following entity renames | an entity's state needs a query, or it stores entity ids |
| `assist` | [Tools for conversation agents](backend/assist.md) | people will ask about its data in words |
| `http` | [HTTP views](backend/http.md), such as pictures for `<img>` | something WebSocket cannot carry |
| `imaging` | [Rendered pictures](backend/imaging.md) at a size, with an on-disk variant cache | it shows thumbnails or sized views of pictures it stores |
| `video` | [Video metadata](backend/video.md) and a Live Photo's hero frame without ffmpeg; posters, browser copies and frames with it | it stores videos or Live Photos |
| `connection` | [A config flow that logs in](backend/connection.md), with reauth and reconfigure, and [polling](backend/polling.md) with backoff and a quota | it talks to a device or service |
| `grants` | [Who may do what](backend/grants.md) with each of its things | its things belong to different people |
| `dev` | [A Home Assistant in Docker](dev.md) to try it in | almost always |

## Adding one later

1. Add the feature to the list in `kit.toml`.
2. Run `mise run kit:update`. It writes the feature's files.

The update writes the feature's kit files. It leaves out the example code a new component
starts with, such as the first card and its test: nothing in your `__init__.py` sets it up. The
feature's page shows what to write.

A new component starts with `dev` alone, and the panel when you answered yes: the rest comes
when the component needs it.

An update never takes a feature away: one taken out of `kit.toml` is put back in the list, with
a note. It also notes the features none of the component's code uses yet. A feature's files stay while `kit.toml` lists it. A kit test fails when one of them is
missing, and warns when one is edited.

<!-- agents -->
- `kit.toml` lists the kit's features the component has.
- A kit file of a feature the component does not have, such as `_kit/access.py` without `grants`,
  comes by adding the feature to `kit.toml` and running `mise run kit:update`.
- `panel` and `cards` share the frontend build: `frontend/`, `package.json`, `vite.config.ts` and
  the `frontend:*` tasks. The first of them brings it.
- A feature added later gets its kit files, not the starter's example code (`.kit-lock.json` lists
  the starter files).
- An update changes none of the component's starter code (under `custom_components/`, `frontend/`
  and `tests/`) and puts back none that was deleted.
- An update never takes a feature away: one taken out of `kit.toml` is put back, with a note.
- An update notes the features that none of the component's code uses yet.
- A kit test fails when `kit.toml` and the kit's files disagree.
<!-- /agents -->
