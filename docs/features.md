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

copier asks about the panel on its own, and `kit.toml` lists it with the others.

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
| `video` | [Video metadata](backend/video.md) and the Live Photo hero-frame time (stdlib boxes), plus ffmpeg posters, transcodes and motion frames on the shared cache | it reads videos or Live Photos it stores, or derives posters, playable copies or frames from them |
| `connection` | [A config flow that logs in](backend/connection.md), with reauth and reconfigure, and [polling](backend/polling.md) with backoff and a quota | it talks to a device or service |
| `grants` | [Who may do what](backend/grants.md) with each of its things | its things belong to different people |
| `dev` | [A Home Assistant in Docker](dev.md) to try it in | almost always |
| `next_ha` | A weekly CI run on the next Home Assistant, stable and beta | it is released to others |

## Adding one later

1. Add the feature to the list in `kit.toml`.
2. Run `mise run kit:update`. It writes the feature's files.

An update never takes a feature away. It warns about kit files that none of the component's code
imports. A feature's files stay while `kit.toml` lists it. A kit test fails when one of them is
missing or edited.

<!-- agents -->
- `kit.toml` lists the kit's features the component has.
- A kit file of a feature the component does not have, such as `_kit/access.py` without
  `grants`, comes by adding the feature to `kit.toml` and running `mise run kit:update`.
- `mise run kit:update` writes the files of the features `kit.toml` lists.
- `panel` and `cards` share the frontend build: `frontend/`, `package.json`, `vite.config.ts` and
  the `frontend:*` tasks. The first of them brings it.
- The update adds what a feature needs to the component's `manifest.json` dependencies:
  `frontend` and `http` for a panel or cards, also `panel_custom` and `websocket_api` for a
  panel, `http` for the http feature (`DEPENDENCIES` in `tools/kit/scripts/kitlock.py`).
- With a frontend, the update adds `zip_release` and `filename` to `hacs.json`: the built files
  are not in git, so HACS installs the release zip.
- A kit test fails while one of those keys is missing.
- With `grants`, the integration draws its own editor with `<domain>/access/grants` and
  `<domain>/access/set`.
- An update keeps the features `kit.toml` lists and never takes one away.
- An update warns about kit files that none of the component's code imports.
- A kit test fails when `kit.toml` and the kit's files disagree.
<!-- /agents -->
