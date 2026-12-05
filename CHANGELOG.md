# Changelog

## 2026.12.0.4

- **Dashboard cards** (feature `cards`): `KitCard` (`frontend/src/kit/kit-card.ts`) draws Home
  Assistant's `<ha-card>`, checks the configuration (`assertConfig`), sizes the card from
  `grid` and `cardSize`, and builds the card editor from `getConfigForm()` with the kit's
  texts; `registerCard()` defines it and lists it in the card picker once. `_kit/cards.py`
  loads the cards' module on every page (`frontend.add_extra_js_url`, from the versioned URL;
  no Lovelace resources) with the config entry. A starter card, `mise run dev:card` (the cards
  on a dashboard of the dev Home Assistant, screenshots). Cards bring the frontend build without
  a panel.
- **HTTP views** (feature `http`): `_kit/http.py`, `View` and `@handler(schema, admin=,
  access=, tokens=)`: the query validated, refusals with 403 (never the 401 Home Assistant
  counts as a failed login), translated errors as JSON; `signed_url()` (the same URL for half
  its lifetime), `cached()` (ETag, 304), `file_response()`, `receive_file()` (streamed uploads
  with a cap) and token access for devices. A kit test fails for a view with
  `requires_auth = False` that does not go through `@handler`.
- **Dark mode fields**: Home Assistant 2026.12's dark mode sets `--wa-form-control-padding-inline`
  to text no browser can use, so Web Awesome's fields lost their padding; the kit now fills a
  variable whose page value is unusable as if the page lacked it.
- **Grants**: `admins`, every user who is an admin when asking. `access.stored`: False
  until grants were stored, for an integration's first grants on a new install.
  `Access.async_listen(listener)` hears every change of the grants and of who they reach
  (users added, removed, made admins or not; a person linked to another user).
- `async_register_panel` called again with another `require_admin` shows the panel to admins
  only, or to everyone, from then on (a panel for everyone once something is shared).
- **The grant editor is gone from the kit** (`frontend/src/kit/grant-editor.ts`): what a grant
  covers differs too much between integrations (a shelf, a folder and the folders below it), so
  each draws its own with the `<domain>/access/grants` and `<domain>/access/set` commands, which
  stay.
- **When the integration is deleted**, `async_remove_entry` removes what it leaves behind
  (`_kit/remove.py`, `async_remove_data`): an entry's own stores and cache folders, and with the
  last entry `.cache/<domain>/` and the grants. A database of people's
  records is `kept` and its place logged. Nothing outside `.storage/<domain>.*` and
  `.cache/<domain>/` can be removed.
- `<wa-icon>` draws Web Awesome's own built-in icons (checkmarks, chevrons, close: Font
  Awesome's, as in Home Assistant) instead of MDI look-alikes, loaded the first time one is
  drawn; a panel or card with only `.path` icons never loads them.
- The build's warning about element names in plain CSS strings no longer counts a path
  (`import "../kit/wa-icon.js"`).
- `dev:panel` checks only the Home Assistant elements a panel uses (`<ha-x>`, `createElement`,
  `customElements.get`), not every `"ha-..."` string (the kit's elements name Home Assistant's
  main window `"ha-main-window"`).
- Packages the kit's Home Assistant elements import (`@lit/context`, `@lit-labs/observers`,
  `memoize-one`, `sortablejs`), and tests resolve packages as a browser does.
- The frontend's file serving moved from `_kit/panel.py` to `_kit/frontend.py` (`Frontend`, of
  which `Panel` is one); `_kit/panel.py` still has its names. The frontend files, tasks and
  `vite.config.ts` come with the panel or cards.
- **The panel's toolbar** has hooks: `renderActions()` (buttons at its end),
  `renderToolbarStart()` (the menu button, or a way back), `heading()` (text or a template) and
  `renderTabs()` (a row under it), so a panel no longer draws its own. The menu button gets
  `hass` and `narrow`.
- **An update while a page is open**: `async_serve_frontend` serves each version from a copy in
  `.cache/<domain>/frontend/<version>/` in Home Assistant's configuration folder (left out of
  backups) and keeps the last three, so a page opened before a HACS update (or a restart) still
  loads its lazy chunks. The kit's test fixtures give each test a temporary configuration
  folder (`hass_config_dir`).
- **Fields**: `valueOf(ev)`, `checkedOf(ev)`, `options(list)` and `Field` for Web Awesome's
  fields (`frontend/src/kit/fields.ts`).
- **`ThemeController`**: the theme variables the page lacks, for `KitPanel` and any other Lit
  element (a card); what the page has is read once per page, theme and light or dark.
- **The build warns** about `wa-*` and the kit's `ha-*` element names used as CSS selectors in
  plain strings (`unsafeCSS(TEXT)`), which it does not rename.
- **`package-lock.json`**: the frontend tasks run `npm install` instead of `npm ci` when the lock
  is behind `package.json`; `kit:update` updates it and says so (commit it).
- **`UV_PROJECT_ENVIRONMENT`** set before mise runs is kept (`mise.toml`), so a sandbox or
  container sharing the folder keeps its own venv.
- The kit's release and a weekly workflow check that the theme variables and Home Assistant's
  elements still match Home Assistant's frontend source.

## 2026.12.0.3

- **Renamed ha-integration-kit** (was ha-component-kit, a name an unrelated React dashboard
  project already uses). The repository moved to `MarZab/ha-integration-kit` and the docs to
  https://marzab.github.io/ha-integration-kit/. A component moves once: set `_src_path` in
  `.copier-answers.yml` to `gh:MarZab/ha-integration-kit`, then `mise run kit:update`.

## 2026.12.0.2

- **Releases** publish again when the version has a CHANGELOG section: the release workflow
  deleted the notes before `gh release create` read them. A test runs the publish step.

## 2026.12.0.1

- **The dev Home Assistant** starts without `default_config` (some twenty integrations fewer:
  discovery, cloud, the recorder with history and logbook, energy, mobile app); Home Assistant
  loads its UI, Settings, people, backups and Assist anyway. The integration logs at debug.
  Onboarding's own integrations (Google Translate, Met, Radio Browser, Shopping List) are
  removed right after it.
- **Tables and rows** (`database` feature): `_kit/rows.py` declares the tables once in Python;
  the schema, the upgrades from every older version, the column lists and the conversion of rows
  come from them, and `Q` builds WHERE clauses with their values as parameters.
  `upgrade_differences` tests the upgrades.
- `kit:status` says "kit" where it said "template".

## 2026.12.0

The first release, for Home Assistant 2026.12.0. The kit's version is the Home Assistant release
it is built for; kit changes before the next one add a fourth number (2026.12.0.1).

- **Start a component** with copier: an integration that passes its own checks and hassfest,
  features chosen in `kit.toml` (panel, database, grants, assist, entities, dev, next_ha), and
  `mise run kit:update` to take the kit's changes (features are added, never removed).
- **Tasks** are mise file tasks in Python, so they run on Linux, macOS and Windows: the kit's in
  `tools/kit/` (`check`, `test`, `lint`, `type`, `hassfest`, `release`, `kit:*`, `dev:*`,
  `frontend:*`), the component's own in `tools/tasks/`. Needs mise 2026.8.13 or newer.
- **Backend**: WebSocket commands and subscriptions (`@command`, `@subscription`), actions
  (`@service`), a database of the integration's own (SQLite with schema upgrades after a copy,
  writes held during a backup, translated disk errors), grants (who may do what with the
  integration's things: people, everyone, automations, voice satellites), Assist tools
  (`@tool`), entities refreshed from the integration's store, and entity renames followed.
- **Frontend**: a Lit + TypeScript + Vite panel on `KitPanel`; typed functions for Home
  Assistant's elements (`Button`, `IconButton`, `Select`, `Input`, `Textarea`, `Switch`,
  `Checkbox`, `Dialog`, `Alert`, `Icon`, `GrantEditor`), native ones in tests; dates that follow
  the user's profile, translations and shared styles; Vitest with a fake `hass`.
- **Development**: a dev Home Assistant in Docker with an admin and a non-admin user,
  `dev:install` through the integration's config flow and subentry flows, screenshots and a
  panel check in Chromium, `devha.py` for scripted checks, `kit:ha` to move to another Home
  Assistant release.
- **Checks**: kit tests for pins against Home Assistant's, brand images, translations and their
  placeholders, translated errors and repair issues, actions in `services.yaml`, `hacs.json`'s
  minimum, and the kit's own files unchanged.
- **CI and releases**: lint (with zizmor, actions pinned by commit), tests, the oldest supported
  Home Assistant, hassfest, HACS, a Windows job and end-to-end checks; a weekly run on the next
  Home Assistant; `mise run release` tags a version and the workflow attaches `<domain>.zip`
  (with the panel built) and any extra files to the GitHub release.
- **Documentation** at https://marzab.github.io/ha-integration-kit/ (also as `llms.txt`), and
  `tools/kit/AGENTS.md` for coding agents, generated from it.
