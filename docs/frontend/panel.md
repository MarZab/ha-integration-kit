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

  protected async firstHass() {                 // when Home Assistant sets hass, and after a reconnect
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
| `firstHass()` | loading the panel's data: once Home Assistant sets `hass`, and again after a reconnect |

An error from `callWS()` in `firstHass()` shows on the page, so a failed load never leaves it
empty. Anywhere else, such as a click handler, catch it and show it yourself:

```ts
private async _add() {
  try {
    await this.callWS({ type: "pantry/add", name: this._name });
  } catch (err) {
    this.showError(err);   // above the content; showError(null) clears it
  }
}
```

### Live updates

`subscribe()` listens to a [subscription](../backend/websocket.md#live-updates) of the
integration:

```ts
protected async firstHass() {
  this.subscribe<{ shelves: Shelf[] }>({ type: "pantry/subscribe" }, (data) => {
    this.shelves = data.shelves;
  });
}
```

The subscription runs while the panel is on the page: it stops when the user leaves and starts
again when they come back. After a dropped connection Home Assistant subscribes again by
itself, and the panel calls `reconnected()`, which runs `firstHass()` again unless you override
it. Subscribing twice to the same message keeps one subscription. A refusal shows as an error.

## Its address

A panel with pages of its own gives each one an address, so the browser's back button and links
work. `navigate()` goes to one, and `addressChanged()` shows it:

```ts
this.navigate(`/shelf/${shelf.id}?sort=name`);  // a new step in the browser's history
this.navigate(`/shelf/${shelf.id}`, true);      // in place of the current one, such as a redirect

protected addressChanged(address: string) {     // "/shelf/jams?sort=name"
  const { pathname, searchParams } = new URL(address, location.origin);
  this.shelfId = decodeURIComponent(pathname.split("/")[2] ?? "");
  this.sort = searchParams.get("sort");
}
```

| You use | What it is |
|---|---|
| `navigate(path, replace?)` | goes to an address in the panel. It does nothing once the user has left the panel, such as when an answer comes late. It does not close an open Home Assistant dialog, such as more-info |
| `addressChanged(address)` | called with the address the panel is opened at, and with each new one: from `navigate()`, a link, the browser's back button |
| `address` | where in the panel the browser is, as its address bar has it: `""` for the panel itself, names encoded. `null` when the user is on another page |

Home Assistant's own `route` property says nothing when only the query changes.

Do not call `history.pushState()` yourself. An answer that arrives after the user has left would
turn the next page's address into the panel's.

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

The elements, layout classes and icons, with code for each, are on [Elements](elements.md).

### Toasts

Source: [frontend/src/kit/toast.ts][] · tests: [frontend/test/kit/toast.test.ts][]

A toast is a short message at the bottom of the panel, such as what was just done:

```ts
this.showToast({
  text: "Deleted plum jam",
  action: { label: "Undo", run: () => this.restore(id) },
});
```

| Field | What it does |
|---|---|
| `text` | the message |
| `action` | a button; using it closes the toast. An error that `run` throws, or its promise rejects with, is shown as a toast, after a newer one if there is one |
| `error` | the error colour, read out at once by screen readers, shown for 10 seconds |
| `duration` | how long it is shown, in milliseconds; 6 seconds by default |

One toast is shown at a time: a new one takes its place. Its time stops while it is pointed at or
focused, and then starts again. Without an action it has a close button. It outlives a dialog it was
shown in, also when the panel removes that dialog in the same step, and goes when its panel does.

An element that is not a `KitPanel` calls `showToast(this, {...})` from `./kit/toast.js`. The toast
belongs to the panel that element is in. The element has to be on the page: when the change can
remove it, such as a row of a list, give the panel instead of `this`.
`closeToast()` closes the toast early. A panel with a bar at the bottom moves toasts above it with
`--kit-toast-bottom`, the distance from the bottom:

```ts
static styles = [KitPanel.styles, css`:host([narrow]) { --kit-toast-bottom: 84px; }`];
```

`--kit-toast-top` puts them at the top instead, that far from the edge, for example over a camera
view whose controls are at the bottom.

While an `ha-dialog` or a bottom sheet is open the toast is inside it, because the browser makes
everything outside a modal inert. Any other modal element, such as a `wa-drawer`, has to say when it is open, or the
toast's button does not respond:

```ts
html`<wa-drawer
  @wa-show=${(e: Event) => e.target === e.currentTarget && setModalOpen(e.currentTarget as HTMLElement, true)}
  @wa-after-hide=${(e: Event) => e.target === e.currentTarget && setModalOpen(e.currentTarget as HTMLElement, false)}
></wa-drawer>`;
```

One that is already open when it is first drawn, such as after a reload at its address, sends no
`wa-show`. Call `setModalOpen(drawer, true)` for it once the panel's `updateComplete` resolves:
before that it is not on the page yet, and the call does nothing.

Use this rather than Home Assistant's own toasts (`hass-notification`), which do not work with a
panel's `ha-dialog` open. One shown before the dialog stays behind it. One shown while it is open
is above it, but its buttons do not respond.

## Styles

Write styles in `css` blocks:

```ts
static styles = [KitPanel.styles, css`...`];
```

The build renames element names in `css` blocks, but not in plain strings. A selector like
`wa-input::part(base)` in a string given to `unsafeCSS()` no longer matches anything once the
element is renamed. The build warns about each one:

```text
frontend/src/pantry/shelf.ts:12: wa-input as a CSS selector in a plain string ...
```

Select by class instead, or move the rule into a `css` block.

## Dark mode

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

On a phone a panel can fill the screen, and has sheets, swipes and long presses: [Phones](phones.md).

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
- `__init__.py` defines `PANEL = Panel(domain=DOMAIN, element=..., title=..., icon=...)`;
  `async_setup_entry` runs `async_serve_frontend(hass, PANEL)`, then `async_register_panel`.
- The panel stays registered across a reload: `async_remove_panel` goes in `async_remove_entry`
  (or where the panel is turned off), not in `async_unload_entry`. Disabling the integration
  removes it without any code: `async_register_panel` watches for it.
- `Panel.url_path` changes the panel's URL (default: the domain); `PANEL_PATH` in `mise.toml`
  then tells `mise run dev:panel` the same path.
- `Panel.config` reaches the element as `this.panel.config`, next to the `version` the kit adds.
- `async_register_panel` again with `dataclasses.replace(PANEL, require_admin=...)` changes at
  once who sees the panel.
- The panel extends `KitPanel`: it loads its data in `firstHass()` (runs once, its errors are
  shown) and draws the page in `renderContent()`.
- Toolbar parts go in `renderToolbarStart()` (the menu button; keep `super`'s), `heading()`,
  `renderActions()` and `renderTabs()`. Override `render()` only for a layout of its own.
- After a reconnect `reconnected()` runs `firstHass()` again; override it when `firstHass()` does
  one-time setup.
- Calls go through `this.callWS<T>(msg)`. An error outside `firstHass()` (a click handler) is
  caught and shown with `this.showError(err)`.
- Live updates use `this.subscribe<T>(msg, onData)` in `firstHass()`, not
  `hass.connection.subscribeMessage`: it follows the panel on and off the page, one per message.
- The address changes only through `this.navigate(path, replace?)`. What it says is shown from
  `addressChanged(address)`, called at the start and on each change; not from `route`, which does
  not change with the query. `this.address` is `null` on another page's address.
- Styles are `` static styles = [KitPanel.styles, css`...`] ``. Dates and texts take `this.loc`
  and `this.language`.
- Home Assistant's `ha-*` elements other than the kit's are loaded only where its own pages need
  them: a panel uses the kit's.
- `mise run dev:panel` (after `mise run dev:install`) saves light, dark and phone screenshots in
  `.dev/screenshots/`; it fails when the element does not appear or the page logs an error.
- `mise run dev:panel` also fails when an `ha-*` element the built panel names is not loaded.
<!-- /agents -->
