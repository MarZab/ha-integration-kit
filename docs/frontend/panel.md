---
title: The panel
feature: panel
---

# The panel

Source: [frontend/src/kit/kit-panel.ts][], [_kit/panel.py][], [vite.config.ts][] · tests:
[frontend/test/kit/kit-panel.test.ts][]

A sidebar panel is the integration's own page in Home Assistant. Making one look like it
belongs there is surprisingly hard: Home Assistant's elements (`ha-button`, `ha-switch`) are
its own and only loaded once some page needs them, its theme variables change between releases, dates
should follow the user's profile, and the browser caches old builds. The `panel` feature gives
you a panel that already gets all that right, written in Lit and TypeScript and built by Vite.

![Pantry's panel: the kit's toolbar and controls](../assets/panel.png)

!!! when "When to use it"
    **Use it** when the integration has things to browse or edit that do not fit entities and the
    config flow: a journal, an agenda, a photo library.

    **Not for** settings: those belong in the config flow and its options.

## A panel

```ts
export class PantryPanel extends KitPanel {
  static properties = { shelves: { state: true } };
  declare shelves?: Shelf[];

  protected async firstHass() {                 // once, when Home Assistant sets hass
    this.shelves = (await this.callWS<{ shelves: Shelf[] }>({ type: "pantry/shelves" })).shelves;
  }

  protected renderContent() {                   // below Home Assistant's toolbar
    return html`${this.shelves?.map((s) => html`<div class="card">${s.name}</div>`) ?? "…"}`;
  }
}
```

`KitPanel` draws the toolbar (with the menu button on phones), calls `firstHass()` once, and
shows errors from `callWS()` instead of an empty page.

## The toolbar

Most panels need more than a title up there: a refresh button, a menu, a way back, tabs.
`KitPanel` draws the toolbar from hooks, so a panel fills in its parts instead of drawing its own:

```ts
protected renderActions() {                     // at the end: icon buttons, a menu
  return html`<ha-button appearance="plain" @click=${this.reload}>
    <wa-icon .path=${mdiRefresh} label="Refresh"></wa-icon></ha-button>`;
}

protected renderToolbarStart() {                // Home Assistant's menu button, or a way back
  return this.shelf ? html`<a class="back" href="/pantry">‹</a>` : super.renderToolbarStart();
}

protected heading() {                           // the panel's title by default; text or a template
  return this.shelf?.name ?? super.heading();
}

protected renderTabs() {                        // a row under the toolbar, nothing by default
  return html`<ha-tab-group>...</ha-tab-group>`;
}
```

The menu button gets `hass` and `narrow`, as in Home Assistant's own panels.
`renderToolbar()` is the whole toolbar, and `render()` the whole panel, for a layout of its own.

And in Python, in `async_setup_entry`:

```python
PANEL = Panel(domain=DOMAIN, element="pantry-panel", title="Pantry", icon="mdi:archive")

version = await async_serve_frontend(hass, PANEL)    # files under a content hash
await async_register_panel(hass, PANEL, version)
```

The URL changes with the content, so a browser never runs last week's build.

`require_admin=True` keeps the panel out of non-admins' sidebars. Registering it again with
another `require_admin` (`dataclasses.replace(PANEL, require_admin=...)`) switches that at once,
for a panel that shows only once something is shared with non-admins.

**An update while a page is open.** HACS replaces the integration's folder while Home Assistant
keeps running. A page opened before the update still runs the old build, and the old build
loads its lazy parts (`chunks/`) later, when they are needed; from the new folder they would be
gone. So `async_serve_frontend` serves each version from a copy of its own, made (in the
executor) in Home Assistant's configuration folder under `.cache/<domain>/frontend/<version>/`,
the place Home Assistant's backups leave out. The copies of the last three versions
(`KEEP_VERSIONS`) are kept and served, also after a restart, so a page left open across an
update and a restart still finds its files; older copies are removed, and nothing else in that
folder is touched. When no copy can be made (a read-only folder, a full disk), it logs a
warning and serves the integration's folder as before.

## Web Awesome elements

Buttons, fields, menus, dialogs and the rest are [Web Awesome](https://webawesome.com/)
elements, the ones Home Assistant's own screens are made of, at the version Home Assistant's
frontend uses (`@home-assistant/webawesome`). Home Assistant makes its own elements from them:
`ha-button` is Web Awesome's button with Home Assistant's look and a brand colour by default,
`ha-dialog` a Web Awesome dialog with Home Assistant's header, close button and footer. The
kit carries those as exact copies: Home Assistant's own source for each, copied whole from
the frontend version the kit pins (copier.yml's `frontend_version`), so they have the same
properties, attributes, events, slots, methods, behaviour and look as in Home Assistant. A
panel has both:

| Write | What it is |
|---|---|
| `<ha-button>`, `<ha-icon-button>`, `<ha-switch>`, `<ha-checkbox>`, `<ha-slider>`, `<ha-input>`, `<ha-select>`, `<ha-dropdown>` with `<ha-dropdown-item>`, `<ha-tab-group>` with `<ha-tab-group-tab>`, `<ha-dialog>` with `<ha-dialog-footer>`, `<ha-split-panel>`, `<ha-tooltip>` | Home Assistant's own, as Home Assistant makes them: import `./kit/ha/button.js`, `./kit/ha/dialog.js`, ... |
| `<wa-…>`, every other element | Web Awesome's, as it makes them, in Home Assistant's colours and spacing: import `@home-assistant/webawesome/dist/components/<name>/<name>.js` |

The rule: an `ha-*` element in a panel is Home Assistant's, with nothing changed. So the kit
carries one only when it can be copied whole: its file and the Home Assistant files it needs,
each copied as it is (decorators turned into the calls TypeScript makes for them, import
paths, element names), or a few kit files in place of Home Assistant's where the copy needs
only a part of one:

| In place of Home Assistant's | The kit's ([frontend/src/kit/ha/internal/][]) |
|---|---|
| `src/data/context` | `context.ts`: the two contexts the elements read (translations for "Close", the app's settings) under Home Assistant's keys, so on Home Assistant's page its own providers answer them; elsewhere the English text |
| `src/types` | `types.ts`: the parts of Home Assistant's types the copies use |
| `src/resources/sortable` | `sortable.ts`: Home Assistant's file, with the type declaration of SortableJS it has elsewhere |

What they are built from is copied too and registered under its Home Assistant name
(`ha-svg-icon`, `ha-dialog-header`, `ha-picker-field`, `ha-combo-box-item`, `ha-row-item`,
`ha-ripple`, `ha-input-helper-text`). `ha-select`'s field shows Home Assistant's `ha-icon`
only for an `icon` it never sets, so that one is left to Home Assistant. They use the npm
packages Home Assistant's do (`@lit/context`, `@lit-labs/observers`, `memoize-one`,
`sortablejs`), in the panel's `package.json`.

One difference stays: Home Assistant's toasts (`hass-notification`, "Saved", "Undo") do not
move into the kit's `ha-dialog`. A modal dialog makes the rest of the page inert, so Home
Assistant moves its toast stack into the topmost open dialog; it knows which dialogs are open
from a list inside its own code (`src/common/dom/open-modals.ts`), which its dialogs add
themselves to and nothing outside its bundle can reach (no event, nothing on `window`). The
kit's copy of `ha-dialog` keeps that list for the integration's own dialogs only. So while a
panel's `ha-dialog` is open, a toast shown before it opened stays behind it, and one shown
while it is open appears above it but its buttons do not respond until the dialog closes.
Show what a dialog's action did inside the dialog, or close the dialog before showing a toast.

Import the ones the panel uses and write their names, so Home Assistant's and Web Awesome's
docs and examples apply as they are; icons are `@mdi/js` imports:

```ts
import "./kit/ha/button.js";
import "@home-assistant/webawesome/dist/components/icon/icon.js";
import { mdiContentSave } from "@mdi/js";

html`<ha-button @click=${this.save}>
  <wa-icon slot="start" .path=${mdiContentSave}></wa-icon> Save
</ha-button>`;
```

Home Assistant's page already has its own copy of these elements under these names, and a
name can be registered only once per page. So the build gives the integration its own copy
under its own names: in agenda's built panel `<ha-button>` is `<agenda-ha-button>` and
`<wa-icon>` is `<agenda-wa-icon>`, in Web Awesome's files and in the panel's code alike, and
the build fails if a plain name is left (in a tag, a lookup such as `querySelector` or a
registration). Write element names literally (`"wa-" + name`, or a name right after a `${...}`,
is not renamed); events (`@wa-show`) keep their names, and other `ha-*` elements of Home Assistant's
(`ha-menu-button`) are left as they are. Tests keep the plain names. Web Awesome's icon
element is the kit's: it draws `.path` and Web Awesome's own icons as MDI, with nothing to
fetch. Every element, layout class and icon, with the code for a panel:
[Elements](elements.md).

Source: [tools/kit/scripts/webawesome.ts][], [frontend/src/kit/wa-icon.ts][],
[frontend/src/kit/ha/][] · tests: [frontend/test/kit/webawesome.test.ts][],
[frontend/test/kit/ha-elements.test.ts][]

## Styles

Write styles in `css` blocks (`static styles = [KitPanel.styles, css\`...\`]`). The build
renames element names in `css` blocks, but not in plain strings: a selector like
`ha-button.primary {}` or `wa-input::part(base)` in a string given to `unsafeCSS()` or a
`<style>`'s text no longer matches anything once the build has renamed the element. The build
warns about each one (`frontend/src/agenda/card.ts:12: wa-input as a CSS selector in a plain
string ...`); select by class instead, or move the rule into a `css` block.

## Dark mode and phones

Use Home Assistant's theme variables (`var(--primary-text-color)`, `cardStyles` from the kit)
and the panel follows the user's theme without extra work. The kit carries those variables too,
from the Home Assistant frontend it is built for (`frontend/src/kit/ha-theme.ts`, generated by
`tools/ha_theme.py`): `KitPanel` sets on the panel only the ones the page does not have, so an
older or newer Home Assistant still looks right, and a theme or the current Home Assistant
keeps control of everything it sets. It does that with `ThemeController`, which any of the
integration's Lit elements (a dashboard card) can use too: what the page lacks is looked up once
per page, theme and light or dark, not once per element, and set again when the user switches
between light and dark:

```ts
class PantryCard extends LitElement {
  private theme = new ThemeController(this, () => this.hass?.themes);
}
```

![The same panel in dark mode](../assets/panel-dark.png){ .shot style="--ratio: 1.58" }
![On a phone](../assets/panel-phone.png){ .shot style="--ratio: 0.51" }

## Building and trying it

`mise run dev:panel` opens the panel in a real browser in light, dark and phone sizes, saves
screenshots, and fails when an element the panel uses never loaded.

--8<-- "tools/docs-tasks/frontend.md"

The frontend tasks install the packages first: `npm ci` from `package-lock.json`, or
`npm install` when the lock is missing or behind `package.json` (a dependency it lacks, or an
older file), which updates `package-lock.json`: commit it.

Built files are not committed: `mise run dev:install` builds them for the dev Home Assistant, and a
release ships them in `<domain>.zip`. Form controls, dates, texts and test helpers are in the
[frontend utilities](utilities.md).

<!-- agents -->
- `_kit/panel.py`: `Panel`, `async_serve_frontend`, `async_register_panel`,
  `async_remove_panel`; `unversioned=True` also serves its files at a fixed URL.
- Build panels on `KitPanel` from `frontend/src/kit/` (toolbar, `firstHass()`, `callWS()`,
  errors). Toolbar parts go in its hooks (`renderActions()`, `renderToolbarStart()`,
  `heading()`, `renderTabs()`), not in an overridden `render()`.
- Other Lit elements of the integration (cards) take the theme variables with
  `new ThemeController(this, () => this.hass?.themes)`.
- `async_serve_frontend` serves each version from a copy in `.cache/<domain>/frontend/`
  (the last three kept); link its files with `module_url()`, not the integration's folder.
- Styles go in `css` blocks. Never put `wa-*` or the kit's `ha-*` element names in CSS
  selectors inside plain strings (`unsafeCSS(TEXT)`, a `<style>`'s text): the build does not
  rename them there (it warns); select by class.
- Use Home Assistant's theme variables; `mise run dev:panel` fails when an element the panel
  uses is not loaded. Built files are not committed.
- Elements: Home Assistant's own (`<ha-button>`, `<ha-switch>`, `<ha-checkbox>`,
  `<ha-dropdown>`, ...: import `./kit/ha/<name>.js`) where the kit has one, Web Awesome's
  (`<wa-select>`: import `@home-assistant/webawesome/dist/components/<name>/<name>.js`) for the
  rest; not native `<button>`/`<input>`. Write their names; the build renames them to the
  integration's own. Write element names literally, never built from strings. Icons:
  `import { mdiX } from "@mdi/js"` and `<wa-icon .path=${mdiX}>`, never icon names as strings.
<!-- /agents -->
