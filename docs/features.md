---
title: Features
---

# Features

Not every integration needs a database or per-user access, and code you do not use is code you
still have to read. So the kit comes in parts. Each component lists the parts it uses in
`kit.toml` at its root:

```toml
features = ["database", "dev", "panel"]
```

| Feature | What it gives you | Take it when |
|---|---|---|
| `panel` | A sidebar panel in Lit + TypeScript, with Home Assistant's controls ([the panel](frontend/panel.md)) | the integration has a page of its own |
| `cards` | Dashboard cards in Lit + TypeScript, loaded on every page, with Home Assistant's card editor ([cards](frontend/cards.md)) | people want its data on their dashboards |
| `database` | An SQLite file with schema upgrades and safe backups ([database](backend/database.md)) | it keeps data of its own that grows |
| `entities` | Entities refreshed from that database, and following entity renames ([entities](backend/utilities.md#entities)) | an entity's state needs a query, or it stores entity ids |
| `assist` | Tools for conversation agents ([Assist](backend/assist.md)) | people will ask about its data in words |
| `http` | HTTP views: files, pictures for `<img>`, uploads, devices with a token ([HTTP views](backend/http.md)) | something WebSocket cannot carry |
| `grants` | Who may do what with each of its things; the integration draws its own editor with `<domain>/access/grants` and `<domain>/access/set` ([grants](backend/grants.md)) | its things belong to different people |
| `dev` | A Home Assistant in Docker to try it in ([the dev Home Assistant](dev.md)) | almost always |
| `next_ha` | A weekly CI run on the next Home Assistant, stable and beta | it is released to others |

Always there, whatever the list says: the tasks, CI, [WebSocket commands](backend/websocket.md),
[actions](backend/actions.md), and the kit tests every component runs.

## Adding one later

Add it to the list, then `mise run kit:update`: the update writes the feature's files. `panel`
and `cards` share the frontend build (`frontend/`, `package.json`, `vite.config.ts`, the
`frontend:*` tasks): the first of them brings it. It also adds what the feature needs to the
component's `manifest.json` (`http`, `frontend`, `panel_custom` in its dependencies) and
`hacs.json` (with a frontend, `zip_release` and `filename`: the built files are not in git, so
HACS installs the release zip); a kit test fails while one is missing.

Features are never taken away by an update: it keeps what is listed, and warns about kit files
none of the component's code imports (delete those by hand if it never will). A kit test fails
when `kit.toml` and the kit's files disagree.

What the kit could do later is in the [roadmap](roadmap.md).

<!-- agents -->
- The kit's features are listed in `kit.toml`; to use one the component does not have (for
  example `_kit/access.py` without `grants`), add it there and run `mise run kit:update`.
<!-- /agents -->
