---
title: The panel
feature: panel
---

# The panel

Source: [frontend/src/kit/kit-panel.ts][], [_kit/panel.py][], [vite.config.ts][] · tests:
[frontend/test/kit/kit-panel.test.ts][]

Give the integration its own page in Home Assistant's sidebar. You write what the page shows, in
Lit and TypeScript. The kit makes it look like it belongs there, with Home Assistant's toolbar,
elements and theme.

![A panel: the kit's toolbar and controls](../assets/panel.png)

!!! when "When to use it"
    **Use it** when the integration has things to browse or edit that do not fit entities and the
    config flow, such as a journal.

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

`KitPanel` draws Home Assistant's toolbar above what you write:

| You write | What it is for |
|---|---|
| `renderContent()` | what the panel shows, below the toolbar |
| `firstHass()` | loading the panel's data, once Home Assistant sets `hass` |

An error from `callWS()` shows on the page, so a failed load never leaves it empty.

## The toolbar

The toolbar has a hook for each of its parts. Fill in the ones the panel needs:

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

For a toolbar of its own, override `renderToolbar()`. For a whole layout of its own, override
`render()`.

## Who sees it

`require_admin=True` on the `Panel` in `__init__.py` keeps the panel out of non-admins'
sidebars. Registering it again with another `require_admin` switches that at once:

```python
await async_register_panel(hass, dataclasses.replace(PANEL, require_admin=False), version)
```

Use that for a panel that shows only once something is shared with non-admins.

## Web Awesome elements

Source: [tools/kit/scripts/webawesome.ts][], [frontend/src/kit/wa-icon.ts][],
[frontend/src/kit/ha/][] · tests: [frontend/test/kit/webawesome.test.ts][],
[frontend/test/kit/ha-elements.test.ts][]

A panel's controls are [Web Awesome](https://webawesome.com/) elements, the ones Home
Assistant's own screens are made of. Home Assistant makes its own elements from some of them, and
the kit has those too:

| Write | What it is | Import |
|---|---|---|
| `<ha-button>` and the other `ha-*` on [Elements](elements.md) | Home Assistant's own, exactly as in Home Assistant | `./kit/ha/<name>.js` |
| `<wa-…>`, every other element | Web Awesome's, in Home Assistant's colours and spacing | `@home-assistant/webawesome/dist/components/<name>/<name>.js` |

Import the ones the panel uses and write their names, so Home Assistant's and Web Awesome's
docs and examples apply as they are. Icons are `@mdi/js` imports. Import Web Awesome's
`wa-icon` as its docs say; the build puts the kit's own in its place:

```ts
import "./kit/ha/button.js";
import "@home-assistant/webawesome/dist/components/icon/icon.js";
import { mdiContentSave } from "@mdi/js";

html`<ha-button @click=${this.save}>
  <wa-icon slot="start" .path=${mdiContentSave}></wa-icon> Save
</ha-button>`;
```

The build gives the integration its own copy of each element, under its own name. Write element
names literally, so the build finds them. A name built from strings, such as `"wa-" + name`, is
not renamed. Neither is a name right after a `${...}`. The build fails when a plain name is left.
Events keep their names, such as `@wa-show`. Tests use the plain names.

Every element, layout class and icon, with the code for a panel, is on [Elements](elements.md).

### Dialogs and toasts

Home Assistant's toasts, such as "Saved", do not work with a panel's `ha-dialog` open:

| The toast is shown | What happens |
|---|---|
| before the dialog opened | it stays behind the dialog |
| while the dialog is open | it shows above the dialog, but its buttons do not respond until the dialog closes |

Show what a dialog's action did inside the dialog, or close the dialog before showing a toast.

## Styles

Write styles in `css` blocks:

```ts
static styles = [KitPanel.styles, css`...`];
```

The build renames element names in `css` blocks, but not in plain strings. A selector like
`wa-input::part(base)` in a string given to `unsafeCSS()` no longer matches anything once the
element is renamed. The build warns about each one:

```text
frontend/src/agenda/card.ts:12: wa-input as a CSS selector in a plain string ...
```

Select by class instead, or move the rule into a `css` block.

## Dark mode and phones

Use Home Assistant's theme variables, such as `var(--primary-text-color)`, and the panel follows
the user's theme. The kit's `cardStyles` is built on them. The kit fills in the variables an older
or newer Home Assistant lacks, so the panel looks right on either.

Another Lit element of the integration gets the same with a `ThemeController`:

```ts
class PantryList extends LitElement {
  private theme = new ThemeController(this, () => this.hass?.themes);
}
```

![The same panel in dark mode](../assets/panel-dark.png){ .shot style="--ratio: 1.58" }
![On a phone](../assets/panel-phone.png){ .shot style="--ratio: 0.51" }

## Trying it

`mise run dev:panel` opens the panel in a real browser in light, dark and phone sizes. It saves
screenshots, and fails when an element the panel uses never loaded.

--8<-- "tools/docs-tasks/frontend.md"

The frontend tasks install the packages first. When `package-lock.json` is missing or behind
`package.json`, they update it: commit it.

Built files are not committed. `mise run dev:install` builds them for the dev Home Assistant, and
a release ships them in `<domain>.zip`.

To test the panel, start from the tests a new component has in `frontend/test/<domain>-panel.test.ts`.
Smaller helpers, such as dates and texts, are in the [frontend utilities](utilities.md).

<!-- agents -->
- `_kit/panel.py` holds `Panel`, `async_serve_frontend`, `async_register_panel` and
  `async_remove_panel`.
- `unversioned=True` on a `Panel` also serves its files at a fixed URL.
- A new component's `__init__.py` defines `PANEL = Panel(domain=DOMAIN, element=..., title=...,
  icon=...)`. In `async_setup_entry` it calls `version = await async_serve_frontend(hass, PANEL)`,
  then `await async_register_panel(hass, PANEL, version)`.
- `async_serve_frontend` serves the files under a content hash, so the URL changes with the
  content and a browser never runs an old build.
- Registering the panel again with another `require_admin` (`dataclasses.replace(PANEL,
  require_admin=...)`) changes who sees it at once.
- Panels are built on `KitPanel` from `frontend/src/kit/`. It draws the toolbar, with the menu
  button on phones, calls `firstHass()` once and shows errors from `callWS()`.
- The menu button gets `hass` and `narrow`, as in Home Assistant's own panels.
- Toolbar parts go in `KitPanel`'s hooks: `renderActions()`, `renderToolbarStart()`, `heading()`,
  `renderTabs()`. An overridden `render()` is only for a layout of its own.
- HACS replaces the integration's folder while Home Assistant keeps running. A page opened before
  an update still runs the old build, which loads its lazy parts (`chunks/`) later.
- `async_serve_frontend` serves each version from a copy of its own, made in the executor, in
  Home Assistant's configuration folder under `.cache/<domain>/frontend/<version>/`. Home
  Assistant's backups leave that folder out.
- The copies of the last three versions (`KEEP_VERSIONS`) are kept and served, also after a
  restart. Older copies are removed. Nothing else in that folder is touched.
- When no copy can be made, such as on a read-only folder or a full disk,
  `async_serve_frontend` logs a warning and serves the integration's folder.
- The frontend's files are linked with `module_url()`, not from the integration's folder.
- Elements are Home Assistant's own where the kit has one: `<ha-button>`, `<ha-icon-button>`,
  `<ha-switch>`, `<ha-checkbox>`, `<ha-slider>`, `<ha-input>`, `<ha-select>`, `<ha-dropdown>`
  with `<ha-dropdown-item>`, `<ha-tab-group>` with `<ha-tab-group-tab>`, `<ha-dialog>` with
  `<ha-dialog-footer>`, `<ha-split-panel>`, `<ha-tooltip>`. Each is imported from
  `./kit/ha/<name>.js`.
- Every other element is Web Awesome's (`<wa-select>`), imported from
  `@home-assistant/webawesome/dist/components/<name>/<name>.js`. Native `<input>` is not used;
  a native `<button>` takes `buttonStyles`.
- Web Awesome is at the version Home Assistant's frontend uses (`@home-assistant/webawesome`).
- The kit's `ha-*` elements are Home Assistant's own source, copied whole from the frontend version
  the kit pins (`frontend_version` in `copier.yml`). They have the same properties, attributes,
  events, slots, methods, behaviour and look as in Home Assistant.
- `ha-button` is Web Awesome's button with Home Assistant's look and a brand colour by default.
  `ha-dialog` is a Web Awesome dialog with Home Assistant's header, close button and footer.
- The kit carries an `ha-*` element only when it can be copied whole: its file and the Home
  Assistant files it needs, each as it is. The copy changes only decorators (into the calls
  TypeScript makes for them), import paths and element names.
- Where a copy needs only part of a Home Assistant file, a kit file in
  `frontend/src/kit/ha/internal/` stands in for it.
- `internal/context.ts` stands in for `src/data/context`: the two contexts the elements read
  (translations for "Close", the app's settings), under Home Assistant's keys. On Home
  Assistant's page its own providers answer them. Elsewhere they give the English text.
- `internal/types.ts` stands in for `src/types`: the parts of Home Assistant's types the copies
  use.
- `internal/sortable.ts` stands in for `src/resources/sortable`: Home Assistant's file, with the
  type declaration of SortableJS it has elsewhere.
- What the copied elements are built from is copied too and registered under its Home Assistant
  name: `ha-svg-icon`, `ha-dialog-header`, `ha-picker-field`, `ha-combo-box-item`,
  `ha-row-item`, `ha-ripple`, `ha-input-helper-text`.
- `ha-select`'s field shows Home Assistant's `ha-icon` only for an `icon` it never sets, so
  `ha-icon` is not copied.
- The copies use the npm packages Home Assistant's do (`@lit/context`, `@lit-labs/observers`,
  `memoize-one`, `sortablejs`), in the panel's `package.json`.
- Home Assistant moves its toast stack (`hass-notification`) into the topmost open modal dialog,
  because a modal dialog makes the rest of the page inert.
- Home Assistant knows which dialogs are open from a list inside its own code
  (`src/common/dom/open-modals.ts`). Nothing outside its bundle can reach that list: there is no
  event and nothing on `window`.
- The kit's `ha-dialog` keeps its own list, for the integration's dialogs only. That is why toasts
  stay behind it.
- Home Assistant's page has its own copy of these elements under the same names, and a name can
  be registered only once per page.
- The build renames every `wa-*` and kit `ha-*` element to the integration's own name, in Web
  Awesome's files and in the panel's code alike: in agenda's built panel `<ha-button>` is
  `<agenda-ha-button>` and `<wa-icon>` is `<agenda-wa-icon>`.
- The build fails when a plain name is left in a tag, a lookup such as `querySelector`, or a
  registration.
- Element names are written literally. `"wa-" + name`, or a name right after a `${...}`, is not
  renamed.
- Events (`@wa-show`) keep their names. Home Assistant's other `ha-*` elements (`ha-menu-button`)
  are not renamed. Tests use the plain names.
- Icons are `import { mdiX } from "@mdi/js"` with `<wa-icon .path=${mdiX}>`, not icon names as
  strings.
- The kit's `wa-icon` draws `.path` and Web Awesome's own icons as MDI, with nothing to fetch.
- Styles are in `css` blocks (`` static styles = [KitPanel.styles, css`...`] ``), where the build
  renames element names.
- The build does not rename element names in CSS selectors inside plain strings
  (`unsafeCSS(TEXT)`, a `<style>`'s text). It warns about each one. Such rules select by class.
- Colours come from Home Assistant's theme variables (`var(--primary-text-color)`, `cardStyles`).
- The kit carries the theme variables of the Home Assistant frontend it is built for, in
  `frontend/src/kit/ha-theme.ts`, generated by `tools/ha_theme.py`.
- `KitPanel` sets on the panel only the variables the page does not have, so a theme or the
  current Home Assistant keeps control of everything it sets. It does that with
  `ThemeController`.
- Other Lit elements of the integration take the theme variables with
  `new ThemeController(this, () => this.hass?.themes)`.
- `ThemeController` looks up what the page lacks once per page, theme and light or dark, not once
  per element. It sets the variables again when the user switches between light and dark.
- The frontend tasks run `npm ci` from `package-lock.json`, or `npm install` when the lock is
  missing or behind `package.json` (a dependency it lacks, or an older file). `npm install`
  updates `package-lock.json`, which is committed.
- Built files are not committed. `mise run dev:install` builds them for the dev Home Assistant;
  a release ships them in `<domain>.zip`.
- `mise run dev:panel` fails when an element the panel uses is not loaded.
<!-- /agents -->
