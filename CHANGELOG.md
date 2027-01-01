# Changelog

## 2027.1.0b0

Built and tested with Home Assistant 2027.1.0b0, which is also the oldest it supports.

### Moving a component

- Your users need Home Assistant 2027.1 before they install the next release of your component.
- Delete the component's `.cache/hassfest`, about 1 GB for each version.
- `mise run kit:ha -- 2027.1.0b0 --min 2027.1.0b0` moves it, and the oldest version in `hacs.json`.
- A file saved by a `VersionedStore` now names its `owner`, next to `version`. A test that compares the
  whole file needs it: `{"owner": {"domain": DOMAIN}}`.

### Changed

- `hassfest` keeps Home Assistant's code once for all components, in your cache folder, and deletes
  versions not used for two weeks.
- `VersionedStore`: a file that cannot be written stops an upgrade with the old file as it was, as
  `async_save` now raises. New: `owner`, which is the integration unless you give the entry.
- The elements, the theme and Web Awesome (3.15.0-ha.1) are those of Home Assistant 2027.1.
  `<ha-split-panel>` has Home Assistant's new divider: a menu to resize with, arrow keys, and
  `default-position` for a double click.

### Fixed

- `<ha-split-panel>` put its halves below each other unless `--ha-split-panel-min` was set.

## 2026.12.4

Built and tested with Home Assistant 2026.12.4.

### Moving a component

- Run `mise run kit:lock` once after `mise run kit:update`, which still runs with the old scripts this
  time. A kit test fails without it. Move a `constraint-dependencies` list of your own into the `test`
  group first.
- Remove your own `async_remove_panel()` for a disabled entry from `async_unload_entry`.
- Name a video preset in every `transcode_tier` call. The nearest to `preview` is `540p`, to `full`
  `720p`. The old names are refused, also in a URL.
- Optional: [move your database](https://marzab.github.io/ha-integration-kit/backend/database/#moving-a-file-from-somewhere-else)
  to `.storage/<domain>/`.

### Added

- [Phones](https://marzab.github.io/ha-integration-kit/frontend/phones/): full-screen panels
  (`static fill`, `renderBottom()`), `<ha-adaptive-dialog>`, `<ha-bottom-sheet>`, `swipeRow()`,
  `hold()`. The phone's keyboard no longer covers a `KitPanel`'s dialogs, sheets and bars; other
  elements use `KeyboardController`.
- [Panel](https://marzab.github.io/ha-integration-kit/frontend/panel/): `navigate()`, `address` and
  `addressChanged()`. Use them instead of `history.pushState()`.
- [`upload()`](https://marzab.github.io/ha-integration-kit/frontend/utilities/): sends a file, and says
  why it failed.
- `mise run kit:lock`: locks the package versions Home Assistant fixes. `kit:update` and `kit:ha` do it
  too.
- `entry_version(DOMAIN)` for tests: the config flow's version. Home Assistant 2027.1 refuses the
  options of an older entry until it is set up. `config_entry` has it already.

### Changed

- `hassfest` uses the Home Assistant the tests run on, not the newest. `weekly:stable` and
  `weekly:beta` run it on newer ones, when `checks` has it.
- New components keep their files in `.storage/<domain>/` (`data_folder()`).
- Video presets are `540p`, `720p` and `1080p`, with a bitrate cap.
- `mise run release` takes a version, such as `1.2.0` or `1.2.0.1`, no longer `patch`, `minor`, `major`,
  `beta`, `rc` or `final`.
- Removed from `_kit/imaging.py`: `shown_point`, `stored_point`, `rotated`, `is_exif`, `EXIF_HEADER`
  and the error `rotate_by_90`.
- The kit's agent instructions no longer say how to write a component's tests.
- `jdx/mise-action` 5.7.1 in every workflow (was 5.6.2). In a workflow of your own, change it yourself.

### Fixed

- A disabled integration's panel stayed in the sidebar until a restart.
- The release workflow refused versions with four numbers.
- Without `hacs.json`, the oldest supported Home Assistant was not checked.

## 2026.12.3.1

- **Toasts with an action, such as Undo**: `this.showToast({ text, action, error })` on a
  `KitPanel`, `showToast(this, {...})` in any other element. Unlike Home Assistant's toasts, its
  button also works while a panel's `ha-dialog` is open, and in another modal, such as a
  `wa-drawer`, that says it is open with `setModalOpen()`. On the
  [Panel](https://marzab.github.io/ha-integration-kit/frontend/panel/) page.
- A `KitPanel` has the attribute `narrow` on narrow screens, for styles: `:host([narrow])`.
- Fixed: a panel or card did not load until Home Assistant restarted, when the integration was
  deleted while its files were being set up, such as when it is added again at once.
- Fixed: `::part(wa-input)` on an `ha-input` styled nothing in a production build. The build renamed
  the part's name in the css like an element's, but the element still exports `wa-input`. Names
  inside `::part()` now stay as they are.
- `npx vite build` works without mise: when `DOMAIN` is not set, the build takes the only
  integration in `custom_components/`.
- Fixed: `mise run kit:update` left `uv.lock` behind when it changed the pins in `pyproject.toml`,
  and `kit:ha` kept a component on kit commits after a newer kit release was out. `kit:ha` now also
  names the files an update left conflicts in. The scripts a component has do the update, so coming
  to this release, run `uv lock` yourself after `kit:update`, and use
  `mise run kit:ha 2026.12.3 --vcs-ref v2026.12.3.1` when the component is on kit commits.
- Fixed: `mise run hassfest` failed with a `FileNotFoundError` when the Python of its cached
  environment was gone, as in a folder used on a Mac and in a sandbox. It makes the environment
  again.
- `jdx/mise-action` 5.6.2 in every workflow (was 5.6.0): it checks the mise it downloads more
  strictly. In a workflow of the component's own, change it yourself.
- **A poster can keep the video's shape**: `poster(..., fit="contain")`, as `render()` does with a
  picture. Drop your own code that works the size out from `inspect()`. Another `fit` is the new
  error `video_invalid_fit` (`fit`, `allowed`): add it to `exceptions` in the translations.
- **A variant has the path of its file**, `variant.path`, for serving a video in parts. Use it
  rather than building the file's name from the key.
- Fixed: posters and motion frames of an odd width or height came out a pixel smaller than asked.
- Fixed: posters and motion frames of a video whose pixels are not square, such as a widescreen
  DVD's, were stretched.
- Fixed: `transcode()` scaled a video smaller than `long_edge` up.
- Fixed: the errors of `_kit/video.py` could name the full path of a file on the host. They name the
  file only. An ffmpeg that cannot be run is a `VideoError` too.
- Fixed: `motion(count=...)` covered only the first 30 s of a longer clip. A filmstrip now spans the
  whole window, with a seek per frame where the frames are far apart. `fps` keeps its 30 s limit.
  With `ignore_editlist` and no `duration` it spans the untrimmed clip, not the trimmed length.
  `VIDEO_VERSION` is `video2`, so every cached poster, transcode and motion run is made again once.
- Fixed: `still_image_time()` could take gigabytes of memory for a corrupt file, or raise
  `MemoryError`. A sample table that does not fit its box or the file is now `None`, and what is
  read is bounded for the whole file.
- Fixed: `inspect()` gave a duration of weeks for a file that marks its duration as unknown. It now
  gives the video track's length, or 0 when that is unknown too.
- **What an editor of JPEG metadata needs is public**, and on the
  [Pictures](https://marzab.github.io/ha-integration-kit/backend/imaging/) page. In
  `_kit/imaging.py`: `jpeg_segments`, `is_exif`, `is_xmp`, `valid_orientation` (these had a leading
  underscore), `STANDALONE_MARKERS` (was `_NO_LENGTH`) and `crs_prefix` (was `_xmp_prefix`; it
  returns the prefix as written, no longer escaped for a regular expression). In
  `_kit/variants.py`: `picture_unreadable` (was `_unreadable`).

## 2026.12.3

Built for Home Assistant 2026.12.3 (frontend 20261125.7), the release the tests and the dev
Home Assistant run on; still supports 2026.12.0 and up. A component moves its own tests and
dev Home Assistant with `mise run kit:ha -- 2026.12.3`.

- Fixed: every test of a newly generated component failed at setup. Nothing pinned `habluetooth`,
  so a new `uv.lock` took a version that Home Assistant's test package does not work with. The
  test group has `pytest-homeassistant[bluetooth]` now, which pins the right one. `kit:update`
  brings it to an existing component: renew `uv.lock` afterwards.
- `jdx/mise-action` 5.6.0 in every workflow (was 5.5.0).
- Fixed: reads of a component's database at the same time could get each other's rows, such as an
  empty list or a missing value. `DatabaseAccess` now runs one call at a time. A component with a
  lock of its own around the connection was not affected.
- Fixed: a write or a close could start while a read whose caller was cancelled still ran.

## 2026.12.2.2

### Settings

- **Repository settings are in `kit.toml`**, and `mise run kit:update` passes them to copier:
  `repository` (was `github_repo`), `release`, `[ci]` and `[ci.github]`.
- **Moving a component to this release**: drop `next_ha` from `features` in `kit.toml` and in
  `.copier-answers.yml`, and add the settings. The installed `kit.py` does not know them yet,
  so the first update passes them with `-d` too. Remove a hand-written
  `release-on-merge.yaml` first, and `next-home-assistant.yaml` afterwards. Required checks
  change names: `check`, `minimum` and `hassfest` become `ci:check`, `ci:oldest-ha` and
  `ci:hassfest`.
- **copier asks for the owner** (no default) and for a **license** (MIT, Apache 2.0 or none).
- **A new component starts with the `dev` feature alone**; add the others in `kit.toml`.

### CI

- **CI checks are tasks.** Every `ci:*` task is a job of `ci.yaml` and every `weekly:*` task a
  job of `weekly.yaml` (which replaces `next-home-assistant.yaml`). `[ci]` chooses the kit's;
  a component adds its own in `tools/tasks/ci/` or `tools/tasks/weekly/`.
- **`[ci.github]` turns CI on GitHub on**, with `steps` each on its own: `hacs`, `codeql`
  (also the workflows), `dependabot`, `dependency_review`, and, off by default, `scorecard`
  and `windows` (the tasks on Windows, never the tests). No block: no `.github/`.
- **A pull request runs the `ci:*` tasks only.** HACS's validation, CodeQL and the dependency
  review run on pushes to `main`; `pull_request = ["hacs", "codeql", "dependency_review"]` in
  `[ci.github]` puts any of them back on pull requests.

### Releases

- **`release = "tag" | "github" | "github-pr" | "none"`.** `github-pr` releases through a pull
  request: `mise run release patch` pushes a branch `release-X.Y.Z`, and the merge tags it and
  publishes. `tag` only tags; `none` has no `release` task.
- **`CHANGELOG.md` needs its `## X.Y.Z` section** before a release; it goes into the release
  commit.
- **`release.yaml` can be called with a tag**, so a tag made in a workflow is released. After
  a merged release pull request it does not run CI a third time: the pull request's checks
  are the gate, so protect `main`.
- Fixed: a new component's first push could publish 0.1.0 with `github-pr`. Only the release
  task's commit is tagged, by a job that runs nothing but git.

### Updating

- **An update keeps the component's starter code** and brings a feature added later as kit
  files only. Before, adding a feature broke the component's check.
- **A failed update leaves the tree as it was.**
- **An edited kit file is a warning**, not a failure; a missing one still fails.
- **`kit.toml` is checked**: an unknown key, feature or value is refused in one line.
- An update removes files only in the kit's folders, and never removes a feature.

### Backend

- Fixed: Home Assistant logged a blocking call at every start of an integration with grants
  on an action or an Assist tool.
- Fixed: a refusal was logged as an ERROR and answered 500 over REST. `NotAllowed` is a
  `ServiceValidationError` (400) now.
- Fixed: a subscription's first data arrived before its result, where the frontend drops it.
- Fixed: `flag("x").added(n)` failed every database upgrade.
- The video functions raise `VideoError` only.

### Frontend

- **`subscribe()` on `KitPanel` and `KitCard`**: live updates that follow the element on and
  off the page, one subscription per message.
- **The cards module is a third of its size** (about 27 KB): the theme loads with the first
  card.

### Starter

- **The `database` feature has starter code**: the store, the backup platform, open and close
  with translated errors, the file kept when the integration is deleted.
- Fixed: the starter's option did nothing; it sets how often the coordinator polls.
- A new component names only the tasks and tools it has.

### Docs and tests

- **`tools/kit/AGENTS.md` holds only the features the component has** (18 KB, was 53 KB), and
  only what the code does not say: traps, decisions and where things are.
- **About half as many kit tests run in a component** (217 instead of 401 with every
  feature), with more of the kit's code covered.
- Releases and CI is rewritten; updating and adopting an existing integration are on Start.

### The kit itself

- **The kit runs the CI its components get.** Its required checks on `main` are `ci:lint`,
  `ci:test` and `ci:test-full`; the generated frontend files are checked weekly and in the
  release.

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
