# Changelog

## 2026.12.0.4

**Breaking**: the kit's element wrappers are gone (`frontend/src/kit/controls.ts`, `elements.ts`,
`ui.ts`, `tags.ts`: `KitButton`, `KitSelect`, `KitDialog`, `KitInput`, `KitSwitch`,
`KitCheckbox`, `KitAlert`, `KitIcon`, `KitIconButton`, `KitTextarea`, `tagName`, `KIT_PREFIX`).
Panels write Web Awesome's own elements (`<wa-input>`, imported one by one from
`@home-assistant/webawesome/dist/components/<name>/<name>.js`) and Home Assistant's own
(`<ha-button>`, imported from `./kit/ha/<name>.js`); the build renames both to the
integration's own names (`<domain>-wa-input`, `<domain>-ha-button`). Icons are `@mdi/js` paths
on `<wa-icon .path=${mdiX}>`. Theme variables come from `ha-theme.ts`, which `KitPanel` fills
where the page lacks them. A panel that imported the wrappers no longer builds after
`kit:update`: replace each with the element above (the Elements docs page shows each one).

- **Connection** (feature `connection`): `_kit/connection.py`'s `ConnectionFlow` asks for the
  connection (`CONNECTION`), checks it (`async_connect`), adds one entry per account, asks only
  for the secret fields on reauth and refuses another account's token (`wrong_account`), and
  changes the connection on reconfigure, keeping a secret left empty. `_kit/coordinator.py`'s
  `KitCoordinator` tries again after a failure (30 s doubling up to an hour, with jitter, never
  later than the next update, also without an interval) and keeps to an optional `Quota` counted
  across restarts. A new component with the feature asks for a host and an API token and has
  `api.py`, a coordinator, a status sensor and their tests. `api_token` is a secret key in
  diagnostics. Pantry keeps a shopping list in a `VersionedStore` (`shopping.py`, versions 1.1 and
  1.2, with fixtures), as the store page's example.
- **Options** (every component, `_kit/options.py`): `OptionsFlowMenu` is Home Assistant's
  `OptionsFlowWithReload` with the steps as schemas (`STEPS`): one step is a form, several are a
  menu with Save, `async_validate()` refuses values, the forms show the saved values and the
  entry reloads when they change. The starter has a one-step options flow (a selector and a
  collapsed section); Pantry a menu. Every test that shows a config, options or subentry flow
  step now fails when one of its texts (fields, sections, menu options, errors, aborts,
  translated selector options) is missing from `translations/en.json`: a component may need texts
  it lacked. The diagnostics test also opens each step of an options menu. `secret_fields()` reads
  Home Assistant's `probatio` schemas.
- **Diagnostics** (every component, `_kit/diagnostics.py`): `entry_diagnostics()` and
  `device_diagnostics()` give the entry, its devices with their entities and states, and what the
  integration passes as `data`, on Home Assistant's own helpers. `REDACT` hides the keys Home
  Assistant's integrations redact most (passwords, tokens, user names, hosts, URLs, places, serial
  numbers, the title and unique id), and the values of secret keys are replaced wherever they
  appear. `tests/kit/test_diagnostics.py` fails when a secret field of the config or options
  flow's first form shows in a download. The starter's `diagnostics.py` uses it and has device
  diagnostics; an existing `diagnostics.py` is the component's own: move it onto the helpers.
- **Versioned Store** (every component, `_kit/store.py`): `VersionedStore` is Home Assistant's
  `Store` with `VERSION`, `MINOR_VERSION` and `UPGRADES` (a step per version, run in order).
  Before an upgrade the file is copied to `.storage/<key>.v<major>.<minor>.<time>` and read
  back; a newer minor version loads unchanged (`keep_unknown()` saves back what this release
  does not know); a newer major version raises `StoreTooNew` (`store_too_new`, translated) and
  nothing is written. `upgrade_differences()` and `tests/kit/test_store.py` load a saved file of
  every version of every store (`tests/fixtures/stores/<Class>/v<major>.<minor>.json`) and find
  steps that are not safe to run twice. The grants' store is `AccessStore` on it and keeps keys it
  does not know: a component with grants adds `store_too_new` to `translations/en.json`.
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
- **`package-lock.json`**: on a dev machine the frontend tasks run `npm install` when the lock is
  behind `package.json` (by its dependencies, not file times); `kit:update` updates it and says
  so (commit it). With `CI` set they run `npm ci` and fail when the two disagree.
- **`UV_PROJECT_ENVIRONMENT`** set before mise runs is kept (`mise.toml`), so a sandbox or
  container sharing the folder keeps its own venv.
- The kit's release and a weekly workflow check that the theme variables and Home Assistant's
  elements still match Home Assistant's frontend source.
- **`Table.update(conn, values, where)`** (`_kit/rows.py`) sets some columns of the rows `where`
  matches, stored as the columns store them; it returns the number of rows changed.
- **The dev Home Assistant's port** is a copier question (`dev_port`, with the `dev` feature):
  `DEV_PORT` in `mise.toml` and the message after `copier copy` use it.
- **WebSocket commands and actions are features** (`websocket`, `actions`), no longer in every
  component: `_kit/websocket.py` and `_kit/services.py` come with them, the panel brings
  `websocket`. An update keeps both for a component that has their files and adds them to
  `kit.toml`.

### Fixed (review of 2026-12-05)
- **`mise run format`** formats before it lints, so a long line the formatter can fix no longer
  stops it.
- **Web Awesome's utility stylesheets** (`layout.css.js`, `text.css.js`) type-check: the kit has
  their declarations in `frontend/src/kit/webawesome-styles.d.ts`.
- **`DatabaseAccess.run` and `write`** return the type of the function they call, so a store
  needs no `type: ignore`.
- **Assist tools**: `_kit/llm.py`'s example offers the tool it defines (`jars`), and imports
  `callback`.

- **Card titles**: a `KitCard` with a title (`header()`) no longer leaves a wide gap under it:
  its `<ha-card>` gets the class `has-header`, and `.content` loses its top padding there, as
  in Home Assistant's own cards.
- **Backups and unloading**: an entry unloaded while a backup waits for a running write no
  longer hangs: the backup does not take the hold of a closing database, and its end releases
  exactly the databases it held, whatever their entry's state.
- **Grants**: a removed person's grants are removed with it (logged); Home Assistant gives the
  entity id to the next person of that name, who no longer inherits them. Set the first grants
  in `async_setup_entry`, not `async_setup`: deleted and added again without a restart,
  `async_setup` does not run again (the docs example did it wrong).
- `@subscription(access=...)` checks the grant again after every change of the grants or of who
  they reach, and ends the subscription with the refusal when it no longer passes. A
  subscription whose panel disconnected while the handler was setting up is stopped at once.
- **When the integration is deleted**: `entry_stores` and `stores` also take `Store` objects
  (pass the integration's own for a store saved with `async_delay_save`: its pending save is
  dropped instead of writing the file again); keys with `/`, `\` or `..` raise `ValueError`;
  `kept` paths stay even inside `.cache/<domain>/`; an ignored discovery no longer stops the
  last entry's cleanup.
- **HTTP views**: a device asking for something that is not there gets 403, not a 401 Home
  Assistant counts as a failed login; `signed_url()` reuses a URL only for the same `lifetime`;
  `@handler(tokens=..., access=...)` raises `ValueError` (a token has no user, so no grant could
  let it in).
- **The build**: the kit's Home Assistant elements looked themselves up under a doubled prefix
  (`shoebox-shoebox-ha-button`), so their "already defined" guard never matched; a name right
  after `${...}` is no longer renamed. Element names are renamed in lookups whose selector has
  quotes or `${...}` parts (`querySelector('wa-option[value="a"]')`) and in css blocks that
  contain css blocks; the string scanner skips regular expressions. The frontend-folder and
  icon-import checks compare paths with forward slashes, so they work on Windows.
- **The build's checks**: the final check also fails on plain `<wa-x>`/`</wa-x>` tags and the
  kit's `<ha-x>` tags, and on names in lookups and `customElements.define`, event names
  included when they appear there; the CSS-string warning also covers descendant selectors
  (`unsafeCSS("wa-dialog .footer {}")`) and a `{` after a `\n`.
- `<wa-icon name=...>` loads Web Awesome's own icons again after a failed load, instead of
  staying empty until the page reloads.
- `ThemeController` reads what the page lacks from the document's root element, not from the
  first card's parent, so every card on a page gets the same variables.
- `tools/ha_elements.py` (and `--check`) fails when a copied element does not declare exactly
  the reactive properties Home Assistant's source declares.
- **Windows checkouts**: components get `.gitattributes` (text files LF, images binary), and the
  kit's file hashes read CRLF as LF, so `tests/kit/test_kit.py` and `kit:status` pass with
  `core.autocrlf=true`; the Windows CI job runs both.
- **Features added later complete `manifest.json` and `hacs.json`**: `kit:update` adds the
  dependencies the kit's modules need (`http`, `frontend`, `panel_custom`, `websocket_api`) and,
  with a frontend, `hacs.json`'s `zip_release` and `filename` (key by key, the component's own
  values kept); kit tests fail while one is missing.
- **Releases from the default branch**: `mise run release` refuses another branch (unless
  `-- --branch`), a detached HEAD, or a branch behind origin; the release workflow does not make
  a tag outside the default branch the latest release.
- The docs build installs the exact versions the template names, without install scripts.
- The docs build passes the build's stricter final check: the icon picker's panel code is text in
  the page, not in its script, and the picker makes its icons with `createElement`.
- Docs: Home Assistant's toasts stay behind the kit's `ha-dialog` (Home Assistant keeps its list
  of open dialogs inside its own code); no grant editor in `copier.yml` and Features; the
  frontend (panel or cards) where only the panel was named; flows for cards, HTTP views and
  cleanup on delete.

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
