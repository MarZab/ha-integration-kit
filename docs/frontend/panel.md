---
title: The panel
feature: panel
---

# The panel

Source: [frontend/src/kit/kit-panel.ts][], [_kit/panel.py][], [vite.config.ts][] · tests:
[frontend/test/kit/kit-panel.test.ts][]

A sidebar panel is the integration's own page in Home Assistant. Making one look like it
belongs there is surprisingly hard: Home Assistant's elements (`ha-select`, `ha-button`) are
only loaded once some page needs them, its theme variables change between releases, dates
should follow the user's profile, and the browser caches old builds. The `panel` feature gives
you a panel that already gets all that right, written in Lit and TypeScript and built by Vite.

![Pantry's panel: the kit's toolbar, controls and grant editor](../assets/panel.png)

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

And in Python, in `async_setup_entry`:

```python
PANEL = Panel(domain=DOMAIN, element="pantry-panel", title="Pantry", icon="mdi:archive")

version = await async_serve_frontend(hass, PANEL)    # files under a content hash
await async_register_panel(hass, PANEL, version)
```

The URL changes with the content, so a browser never runs last week's build.

## Dark mode and phones

Use Home Assistant's theme variables (`var(--primary-text-color)`, `cardStyles` from the kit)
and the panel follows the user's theme without extra work:

![The same panel in dark mode](../assets/panel-dark.png){ .shot style="--ratio: 1.58" }
![On a phone](../assets/panel-phone.png){ .shot style="--ratio: 0.51" }

## Building and trying it

`mise run dev:panel` opens the panel in a real browser in light, dark and phone sizes, saves
screenshots, and fails when an element the panel uses never loaded.

--8<-- "tools/docs-tasks/frontend.md"

Built files are not committed: `mise run dev:install` builds them for the dev Home Assistant, and a
release ships them in `<domain>.zip`. Form controls, dates, texts and test helpers are in the
[frontend utilities](utilities.md).

<!-- agents -->
- `_kit/panel.py`: `Panel`, `async_serve_frontend`, `async_register_panel`,
  `async_remove_panel`; `unversioned=True` also serves its files at a fixed URL.
- Build panels on `KitPanel` from `frontend/src/kit/` (toolbar, `firstHass()`, `callWS()`,
  errors).
- Use Home Assistant's `ha-*` elements and theme variables; `mise run dev:panel` fails when an
  element the panel uses is not loaded. Built files are not committed.
<!-- /agents -->
