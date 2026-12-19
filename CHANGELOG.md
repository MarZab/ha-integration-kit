# Changelog

## 2026.12.2.2

### Settings

- **Repository settings in `kit.toml`**, passed back to copier by `mise run kit:update`:
  `repository` (the URL, for `manifest.json`'s links only; was `github_repo`), `release`
  (see Releases), `[ci]` and `[ci.github]` (see CI).
- **Moving a component to this release**: drop `next_ha` from `features` in `kit.toml` and in
  `.copier-answers.yml` (the old `kit.py` keeps every feature, and `next_ha` is no longer one),
  and add the settings. Its installed `kit.py` does not know them yet, so the first update
  passes them with `-d` too. A hand-written `release-on-merge.yaml` goes first: the kit writes
  its own. Delete `next-home-assistant.yaml` after the update (`weekly.yaml` replaces it).
  Required checks change names: `check`, `minimum` and `hassfest` become `ci:check`,
  `ci:oldest-ha` and `ci:hassfest`.
- **copier asks for the owner** (`codeowner`, a GitHub user name) before the repository, with
  no default: it was the kit author's name, which ended up in other people's `manifest.json`,
  links and `LICENSE`. The repository's default URL follows it.
- **A `license` question**: MIT (the default), Apache 2.0, or none (no `LICENSE` file). It is
  written once; existing components keep their file.
- **A new component starts with the `dev` feature alone** (and the panel when chosen), not with
  six features its starter code never used. Add the others in `kit.toml`.
- Fixed: `hacs.json` asked for a release zip that nothing published, with a frontend and
  `release = "tag"` or `"none"`. The zip keys are written only with a GitHub release.

### CI

- **CI checks are tasks.** `[ci]` in `kit.toml` has `checks` and `weekly`: the kit's
  `ci:check`, `ci:oldest-ha`, `ci:hassfest`, `weekly:stable` and `weekly:beta` (all by default).
  CI runs every `ci:*` task and weekly every `weekly:*` task, each a job named as the task; a
  component adds its own in `tools/tasks/ci/` or `tools/tasks/weekly/` (such as e2e, which was
  a fixed job). `weekly.yaml` replaces `next-home-assistant.yaml` and the `next_ha` feature.
- **`[ci.github]`: CI on GitHub**; no block: no `.github/`. Its `steps`, each on its own:
  `hacs`, `codeql` (Python, TypeScript and the workflows), `dependabot` (security updates
  only), `dependency_review`, `scorecard` (not by default: it grades review habits a
  one-person repository cannot meet). It needs a repository on github.com: with another
  host's URL it is off by default, and asking for it is refused. `dependency_review` needs
  the repository's dependency graph (a GitHub setting): without it the check fails with
  "Forbidden".
- **A `windows` step** (off by default) runs setup, the task list, lint and `kit:status` on
  Windows, for a component whose contributors work there. Never the tests: Home Assistant's
  test dependencies do not all build on Windows.
- A newer push to a pull request stops its older CI run; other runs always finish.
- Fixed: `ci:oldest-ha` always failed without a `hacs.json`. It reads `min_ha_version` from
  `.copier-answers.yml` then.
- Fixed: `weekly.yaml` ran `setup` without `--locked` and printed no dev Home Assistant log,
  unlike `ci.yaml`.

### Releases

- **`release = "tag" | "github" | "github-pr" | "none"` in `kit.toml`.** `github` is the old
  release; `github-pr` releases through a pull request; `tag` only tags; `none` has no
  `release` task. The GitHub ones need `[ci.github]`. The release scripts are generated only
  with a mode that uses them.
- **`mise run release patch`** (no `--` needed) commits the version (`manifest.json` and the
  stamps) with `CHANGELOG.md`, whose `## X.Y.Z` section is now required (an uncommitted edit
  goes into the release commit).
  - `github-pr` pushes the commit on a new branch `release-X.Y.Z` and prints the link for the
    pull request. On the merge `release-on-merge.yaml` tags it and calls `release.yaml`.
  - `github` and `tag` push the commit and the tag at once; a refused push keeps the
    `CHANGELOG.md` edit.
  - `--branch` releases a fix directly from another branch. Without a terminal the task prints
    the plan and says it needs `--yes`.
  - The task follows what `kit:update` last wrote (`.copier-answers.yml`), not `kit.toml`, so a
    changed setting takes effect with its files.
- **`release.yaml` can be called with a tag** (`on: workflow_call`, input `tag`): a tag pushed
  with Actions' `GITHUB_TOKEN` starts no workflow, so a tag made in a workflow was never
  released until now. A pushed tag still releases on its own.
- `mise run release` connects to origin twice, once for all its checks and once for the push
  (it was up to five times), so a key or password is asked for twice at most.
- Fixed: a new component's first push published 0.1.0 with `github-pr`, and so did a version
  changed by hand with a CHANGELOG section. `release-on-merge.yaml` tags only when the push
  brought the release task's commit, `Release vX.Y.Z` (a squash merge's ` (#12)` allowed).
- Fixed: the tag job's token was available to every tool it installed. The tag job can only
  read; a push job that runs nothing but git makes the tag and pushes it.

### Updating

- **`kit:update` removes files only in the kit's folders** (`tools/kit/`, `tests/kit/`,
  `_kit/`). A kit file elsewhere that the settings no longer choose, such as a workflow, stays
  with a warning. A feature taken out of `kit.toml` is never removed by an update.
- **An edited kit file is a warning** (`KitEditedWarning`), not a failure: a component can try
  a kit change before the kit releases it. A missing kit file still fails; `mise run
  kit:status` lists the edited ones and exits 0.
- **The lock lists the workflows the kit renders** (`codeql.yaml`, `dependabot.yml`, with a
  digest for each rendering), so an edit to one warns too.
- Fixed: adding a feature later broke the component's check. The update wrote the starter's
  example code, which nothing in an existing `__init__.py` sets up. It leaves those files out
  and says so (`.kit-lock.json` lists the starter files), and every later update keeps the
  component's starter code as committed. A starter file the component deleted stays deleted.
  Without a terminal the update no longer stops at a question the new feature brings.
- Fixed: a failed update left `.copier-answers.yml` on the new version with half its files.
  The update puts the clean tree back, whether copier failed or a step after it.
- Fixed: the update told a component to delete the files of a feature `kit.toml` lists, which
  then failed the kit test. It notes the unused feature and says the files stay.
- Fixed: a misspelt key, feature or value in `kit.toml` was ignored or a page of traceback.
  `kit:update` refuses it in one line, before anything changes.
- Fixed: `kit:ha` failed on a component past the newest release. It stays on the kit commit
  the component has.
- Fixed: WebSocket commands without a panel had no `websocket_api` dependency. The update
  adds it and the kit test asks for it.
- The update's and copier's messages name `uv.lock` and `package-lock.json` to commit. hassfest
  no longer prints git's detached-HEAD advice.
- **Starting from a checkout of the kit** is on the Start page. `kit:update` says in one line
  when `.copier-answers.yml` names a kit folder that is not there (a relative path), instead
  of copier's traceback.

### Backend

- **Grants.** Fixed: Home Assistant logged a blocking call at every start of an integration
  with a grant on an action or an Assist tool (`_kit` imported the grants module by a relative
  name; a kit test now fails on a relative `import_module`). A refusal was logged as an ERROR
  and answered 500 over REST: `NotAllowed` is a `ServiceValidationError` (400), and a refused
  WebSocket command, also one refused by the handler's own `access.require()`, is answered
  with its code and translation, without the log line. `async_setup_access` refuses a kind the
  editor's commands could not name. The grant tests of commands, actions and tools are
  separate, each skipped without its feature (a component with `grants` but without `actions`
  failed them).
- **WebSocket.** Fixed: a subscription's first snapshot arrived before its result, where the
  frontend drops it. What a handler sends while it sets up is sent after the result, in order.
- **Database.** Fixed: `flag("x").added(n)` failed every upgrade (`flag()` has `DEFAULT 0`
  now). A database upgrade that kept failing made a copy of the database on every retry of the
  setup: the retries use the first copy while the database holds the same.
- **Stores.** Fixed: a store's upgrade copies stayed after the integration was deleted.
  `async_remove_data` removes the copies of the stores it removes.
- **Video.** Fixed: `poster`, `transcode` and `motion` raised imaging's `ImageError` for a
  missing source and a `ValueError` for a `maxrate` such as `"1M"`. Both are `VideoError` now.
- **Polling.** A coordinator with a quota that is refreshed without
  `async_config_entry_first_refresh` loads its count first. `tests/kit/test_connection.py`
  skips adding a second account when the component takes one entry.
- **Options.** Fixed: a `tests/conftest.py` that gives the entry options (`entry_options`)
  failed four kit tests in `tests/kit/test_options.py`; they start without options now. The
  example in `_kit/options.py` annotates `STEPS` (ruff refused it as written).

### Frontend

- **`subscribe()` on `KitPanel` and `KitCard`**: live updates from a `@subscription` command.
  It stops when the element leaves the page, starts again when it is back, and keeps one
  subscription per message (whatever the order of its keys), so the default `reconnected()`
  no longer doubles it. A refusal shows as the element's error and goes once the subscription
  works. `fakeHass()` has `subscribed` and `push(type, data)` for tests.
- **The cards module is a third of its size on every Home Assistant page** (about 27 KB, was
  84 KB): `KitCard` loads the theme variables with the first card, not with the module. A
  card's first frame may be drawn before them.
- `KitCard.getStubConfig` may be `async`.
- Fixed: a required `ha-input` showed two asterisks in a panel. The theme filled in Web
  Awesome's own required marker, which Home Assistant leaves unset.

### The dev Home Assistant

- `DEV_PROJECT` names the dev Home Assistant's Compose project, for a second checkout of one
  component.
- Fixed: `dev:panel` could screenshot Home Assistant's loading screen. It waits for it to go.

### Starter

- Fixed: the starter's options did nothing. With `connection` the one option, how often it
  polls, sets the coordinator's interval; without it a new component has no options flow.
- Fixed: the starter's typed config entry was defined in `__init__.py`, an import cycle for any
  module `__init__.py` imports. It is in `coordinator.py`, or in `const.py` without one.
- Fixed: the starter failed lint with `connection` and a panel or cards (import order). A kit
  test lints it for every pair of the answers it depends on.
- Fixed: a new component named things it does not have. Its `README.md`, `AGENTS.md`,
  `tools/README.md`, `mise.toml`, `pyproject.toml` and `CHANGELOG.md` follow `dev`, the release
  mode, the `hacs` step and the frontend.
- Tests ignore Home Assistant's own `NotAppKeyWarning`. In an existing component, add that
  line to `filterwarnings` in `pyproject.toml` by hand.
- **The `database` feature has starter code**: `database.py` (one example table, the store,
  the file's path), `backup.py` (writes wait while a backup copies the file), the open and
  close in `__init__.py` with a translated error for a damaged database or one of a newer release, the file
  kept when the integration is deleted, its size and schema version in diagnostics, and
  tests. With `connection` the coordinator holds the store. As with every feature, one added
  later brings only its kit files.

### The kit's tests in a component

- **About half as many tests run in a component** (217 instead of 401 with every feature, 74
  instead of 84 in the frontend), with more of the kit's code covered. The check of the
  kit's files is one test, not one per file (183 of them): it still fails on a missing file
  and warns once for each edited one. Gone are tests of Home Assistant's own elements and
  permissions, tests that repeated another test's path, and repeated parameter values.
- Tests that could not fail are fixed (the poster's hero frame, the motion frame count, the
  secrets of the component's forms, the theme's light values, the dialog's events), and
  behaviour without a test has one: ffmpeg failing or timing out, the motion window and its
  300 frames, the limit of remembered signed URLs, secrets in subentries, a card module's new
  version, the cache folder as an entry folder, an overridden options `schema()`, an async
  `getStubConfig`, a card's `preview`, the theme loading with the first card, an overridden
  `reconnected()` and `render()`.

### Docs and agent instructions

- **`tools/kit/AGENTS.md` holds only the features the component has** (18 KB for a new
  component, was 53 KB) and only what the code does not say by itself: traps, decisions and
  where things are. It points to the kit's source for the rest. `.kit-lock.json` lists it with
  `*`: the kit's file, whatever it holds.
- Releases and CI is rewritten and shorter. How an update follows `kit.toml`, and adopting an
  existing integration, are on Start. Home Assistant versions (`kit:ha`) are on Testing. The
  imaging and video pages follow the writing guideline. The roadmap left the docs.
- Fixed: statements that contradicted the code, on most pages.

### The kit itself

- **The kit runs the CI its components get.** Its `ci.yaml`, `weekly.yaml`, `codeql.yaml` and
  `dependency-review.yaml` are written from the template's (`tools/own_ci.py`, in
  `mise run lock`); its checks are `ci:*` and `weekly:*` tasks (`ci:lint`, `ci:test`,
  `ci:test-full`, `ci:drift`, `weekly:drift`), which are the new required checks on `main`.
  `drift.yaml` is gone, and so is the kit's Windows job (a component can turn one on).
- The kit releases through a pull request; its tag is pushed by a job that runs nothing but
  git.
- Fixed: `mise run lint` linted the newest tag, not the template as it is. It renders `HEAD`
  (with uncommitted changes) now, with every workflow the settings can write.
- A kit test updates a component made from the newest release to the kit as it is.

## 2026.12.2.1

### Fixed

- **`mise run kit:update` rejected the `imaging` and `video` features.** `kit.py`'s feature table
  (`FEATURE_USES`, which the update checks `kit.toml` against) was missing `imaging` and `video`,
  so a component using either could not update ("unknown features in kit.toml: ['imaging',
  'video']"). Both are listed now, and a test keeps `FEATURE_USES` in step with `copier.yml`'s
  feature choices.

### Changed

- **`mise run kit:update` no longer hard-fails on a feature newer than the installed kit.** A
  `kit.toml` feature the component's current `kit.py` does not know is now a warning and is passed
  to copier, which checks it against the template being updated to (a real typo still fails there).
  A component can adopt a feature newer than its own kit in one step, instead of being blocked by
  its older `kit.py` before the update that would bring the newer one.

## 2026.12.2

Built for Home Assistant 2026.12.2 (frontend 20261125.5), the release the tests and the dev
Home Assistant run on; still supports 2026.12.0 and up. A component moves its own tests and
dev Home Assistant with `mise run kit:ha -- 2026.12.2`.

### New

- **Imaging and video on a shared on-disk cache** (features `imaging` and `video`): one
  `VariantCache` (`_kit/variants.py`) holds every derived blob — one per source and parameters,
  aged least-recently-used within a byte budget, single-flight — and each producer folds its own
  `VERSION`, so ageing one leaves the other's in place.
  - *Imaging* renders a picture to a size — crop (opt-in), EXIF orientation, fit cover or contain
    — as a baseline JPEG; `use_crop` and `progressive` are the caller's choice (both default off,
    both in the key). HEIC is opt-in: the module imports neither Home Assistant nor pillow-heif,
    so a component that wants it adds pillow-heif and registers the opener at setup ([Imaging]).
  - *Video* reads metadata with the standard library alone — content type, brand, codec,
    displayed dimensions (swapped for a 90/270° track), duration, creation time, display rotation
    and a Live Photo's hero-frame time (through the edit list). With Home Assistant's ffmpeg it
    also makes `poster()` stills, `transcode()` tiers (`long_edge`/`crf`, with shared `preview`
    and `full` presets) and `motion()` frame sequences (by `fps` or `count`); `poster()` and
    `motion()` take `ignore_editlist` to reach a trimmed clip's full length ([Video]).

### Fixed

- `KitPanel` reloads on reconnect (a dropped-and-resumed websocket, a Home Assistant restart) by
  clearing the error and calling `reconnected()` (default `firstHass()`) on each "ready", instead
  of staying on a stale screen; it also never renders "[object Object]", falling back to "Unknown
  error". Override `reconnected()` when first-load setup must not repeat ([Panel]).
- A panel no longer crashes to a blank screen after a HACS update: the build registers its
  renamed elements idempotently, so Home Assistant re-evaluating the module does not throw.
- An http-feature integration with grants no longer logs a blocking-call traceback on each 4xx:
  `_kit/http.py` resolves `access.py` once at import, not per request.

### Kit

- The kit now releases through a pull request: `release.yaml` tags the merge commit after CI
  passes, so a version is never tagged before its tests are green. `mise run release` shows the
  pending version; nothing pushes to `main` by hand. This changes only how the kit itself is cut —
  components are unaffected.

## 2026.12.0.4

### What a component has to do

- **Element wrappers are gone** (`KitButton`, `KitSelect`, `KitDialog`, ... in
  `frontend/src/kit/controls.ts`, `elements.ts`, `ui.ts`, `tags.ts`). A panel uses Web Awesome's
  elements and the kit's copies of Home Assistant's (`<ha-button>`); the build renames both to the
  integration's own names. A panel that used the wrappers does not build until each is replaced
  ([Elements]).
- **WebSocket commands and actions are features** (`websocket`, `actions`): list the ones the
  component uses in `kit.toml` before updating, or their kit files are removed.
- **The grant editor is gone**: the panel draws its own with `<domain>/access/grants` and
  `<domain>/access/set`. Set the first grants in `async_setup_entry` when `access.stored` is
  False ([Grants]).
- **Flow texts are checked**: a test that shows a config, options or subentry flow step fails
  when one of its texts is missing from `translations/en.json`.
- **Diagnostics**: move `diagnostics.py` onto `entry_diagnostics()` and `device_diagnostics()`;
  a kit test fails when a secret field of a flow shows in a download ([Diagnostics]).
- A component with grants adds `store_too_new` to its translations (the grants' store is now a
  `VersionedStore`).

### New

- **Connection** (feature `connection`): a config flow that checks the connection, with reauth
  and reconfigure, and `KitCoordinator`, which retries with backoff and keeps to a quota
  ([Connection], [Polling]).
- **Options**: `OptionsFlowMenu`, Configure as a menu of steps with Save ([Options]).
- **Saved data**: `VersionedStore`, Home Assistant's `Store` with upgrade steps, a copy before
  each upgrade and newer files refused ([Saved data]).
- **Dashboard cards** (feature `cards`) and **HTTP views** (feature `http`) ([Cards],
  [HTTP views]).
- **When the integration is deleted**: `async_remove_data` removes what it leaves behind
  ([Utilities]).
- **Panels**: toolbar hooks, theme variables for any element (`ThemeController`), field helpers,
  and open pages keep working across an update ([Panel]).
- **Grants**: `ADMINS`, `access.stored`, `async_listen` ([Grants]).
- `Table.update`; the dev Home Assistant's port is a copier question (`dev_port`);
  `kit:update` adds the `manifest.json` and `hacs.json` keys a feature needs and updates
  `package-lock.json`; Windows checkouts (`.gitattributes`); releases only from the default
  branch.

### Fixed

- Fields lost their padding in Home Assistant 2026.12's dark mode.
- A backup could hang when an entry was unloaded during it.
- A removed person's grants went to the next person of the same name.
- A subscription kept running after its grant was taken away.
- `mise run format` stopped on a long line it could fix.
- Components' CI had a Windows job that always failed: it ran the kit tests, which install Home
  Assistant, and some of its test dependencies do not build on Windows. Components have no
  Windows job now; the kit's own CI checks that the kit works there (a generated component's
  setup, task list, lint, release and `kit:status`).
- The kit did not check out on Windows: three template file names had a `|`.

[Elements]: https://marzab.github.io/ha-integration-kit/frontend/elements/
[Grants]: https://marzab.github.io/ha-integration-kit/backend/grants/
[Diagnostics]: https://marzab.github.io/ha-integration-kit/backend/diagnostics/
[Connection]: https://marzab.github.io/ha-integration-kit/backend/connection/
[Polling]: https://marzab.github.io/ha-integration-kit/backend/polling/
[Options]: https://marzab.github.io/ha-integration-kit/backend/options/
[Saved data]: https://marzab.github.io/ha-integration-kit/backend/store/
[Cards]: https://marzab.github.io/ha-integration-kit/frontend/cards/
[HTTP views]: https://marzab.github.io/ha-integration-kit/backend/http/
[Utilities]: https://marzab.github.io/ha-integration-kit/backend/utilities/#when-the-integration-is-deleted
[Panel]: https://marzab.github.io/ha-integration-kit/frontend/panel/
[Imaging]: https://marzab.github.io/ha-integration-kit/backend/imaging/
[Video]: https://marzab.github.io/ha-integration-kit/backend/video/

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
