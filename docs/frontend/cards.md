---
title: Dashboard cards
feature: cards
---

# Dashboard cards

Source: [frontend/src/kit/kit-card.ts][], [_kit/cards.py][], [_kit/frontend.py][] · tests:
[frontend/test/kit/kit-card.test.ts][], [tests/kit/test_cards.py][]

A card puts the integration's data on the dashboards people already look at. Home Assistant
only needs a custom element, but a good one also checks its configuration, sizes itself in both
dashboard layouts, offers an editor, follows the theme, and is loaded on every dashboard without
the user adding a resource. The `cards` feature does those, with the same Lit, TypeScript and
Vite build as [the panel](panel.md) (an integration can have both, or cards alone).

!!! when "When to use it"
    **Use it** when people want the integration's things on their dashboards: today's agenda, a
    shelf's jars, a photo of the day.

    **Not for** what an entity already shows well: Home Assistant's own cards show entities.

## A card

```ts
export class ShelfCard extends KitCard<ShelfConfig> {
  static grid = { columns: 6, rows: 3, min_rows: 2 };   // sections view: 12 columns, 56px rows
  static cardSize = 3;                                   // masonry view: 50px rows

  static assertConfig(config: CardConfig) {             // setConfig() checks it
    if (typeof config.shelf !== "string") throw new Error("shelf: the shelf's id");
  }

  static getStubConfig(hass?: HomeAssistant) {          // a new card from the card picker
    return { shelf: "jams" };
  }

  protected async firstHass() {                         // once, when hass is set
    this.jars = (await this.callWS<{ jars: Jar[] }>({ type: "pantry/jars", shelf: this.config!.shelf })).jars;
  }

  protected renderContent() {
    return html`<div class="content">${this.jars?.length ?? "…"} jars</div>`;
  }
}
```

and in `frontend/src/<domain>-cards.ts`, the module Home Assistant loads:

```ts
registerCard({
  type: "pantry-shelf-card",
  element: ShelfCard,
  name: "Pantry shelf",
  description: "The jars on one shelf.",
  preview: true,
});
```

`KitCard` draws Home Assistant's `<ha-card>` around `renderContent()` (with `header()` as its
title), shows errors from `callWS()` in the card, calls `firstHass()` once, and answers
`setConfig()`, `getCardSize()` and `getGridOptions()` from its static parts. An error thrown by
`assertConfig` is shown by Home Assistant as its error card, with the message.
`registerCard` defines the element once and lists the card in the card picker
(`window.customCards`) once.

**The tag is permanent.** A dashboard stores the card as `type: custom:pantry-shelf-card`;
renaming the tag after a release breaks every dashboard that has it. Name it
`<domain>-<name>-card` (domain with dashes); the build leaves it as it is (it renames only Web
Awesome's and the kit's `ha-*` elements, [the panel](panel.md#web-awesome-elements)).

**`<ha-card>` is Home Assistant's.** Home Assistant asks custom cards not to rely on its
built-in elements, which load only where its own pages need them; `<ha-card>` is the
exception: every card on a dashboard is in one, so it is always defined there, and it is what
makes a custom card look like the rest (background, border, radius, shadow and the theme's
card variables). The kit uses it, not a copy.

## Size

Sections view: `grid` is the default size, in 12 columns of a section (use 3, 6, 9 or 12) and
56px rows; `min_rows`, `max_rows`, `min_columns` and `max_columns` limit what the user can drag;
no `rows` lets the card take its own height. Masonry view: `cardSize`, in rows of 50px, places
the cards in columns.

## The editor

`static getConfigForm()` gives Home Assistant's own form editor a schema of
[selectors](https://www.home-assistant.io/docs/blueprint/selectors/), the same as in automations,
so the card needs no editor element:

```ts
static getConfigForm() {
  return configForm(
    [
      { name: "shelf", required: true, selector: { select: { options: SHELVES } } },
      { name: "title", selector: { text: {} } },
    ],
    TEXTS,                       // { en: { shelf: "Shelf", shelf_helper: "Its jars" }, sl: {...} }
    ShelfCard.assertConfig,      // a config the form cannot show: the YAML editor instead
  );
}
```

Labels and helper texts come from the kit's texts (`<field>` and `<field>_helper`, in the
user's language); a field without one gets Home Assistant's own (`entity`, `name`, `icon`...).
A card that needs more than a form defines `static async getConfigElement()` and loads its
editor with `import()`, so the module every page loads stays small:

```ts
static async getConfigElement() {
  await import("./shelf-card-editor.js");
  return document.createElement("pantry-shelf-card-editor");
}
```

## Texts, dates and the theme

Texts through `translator(TEXTS, this.language)`, dates through `this.loc` (the
[utilities](utilities.md)). Use Home Assistant's theme variables
(`var(--primary-text-color)`, `var(--ha-card-background)`); the card sets the ones the page lacks
with `ThemeController`, looked up once per page for all the cards on it. Web Awesome's elements
and the kit's `ha-*` ones work as in the panel ([Elements](elements.md)): import them in the
card that uses them, not in the cards' module.

## Loading

In Python, with the config entry:

```python
async def async_setup_entry(hass, entry):
    await async_setup_cards(hass, FRONTEND)      # FRONTEND = Frontend(domain=DOMAIN), or the PANEL

async def async_unload_entry(hass, entry):
    async_remove_cards(hass, FRONTEND)
```

`async_setup_cards` serves the built files under their version (as the panel's: a copy kept
across updates, [the panel](panel.md)) and adds the module to every page of Home Assistant's
frontend with `frontend.add_extra_js_url`, the way Home Assistant offers integrations. It does
not write a Lovelace resource: nothing is stored in the user's dashboards, it works in YAML-mode
dashboards too, an update changes the URL so no browser keeps an old card, and removing the
integration leaves nothing behind. A missing build raises the kit's `FrontendMissing`
(`exceptions.frontend_missing`).

**Cast.** Home Assistant's Cast receiver does not load these modules, so a dashboard cast to a
Chromecast shows the integration's cards as missing. Not handled yet (a resource only for Cast
would be).

## Testing

Vitest: `setConfig()` refuses a bad configuration, `getStubConfig()` gives one it accepts, the
card renders from a fake `hass` (`fakeHass({}, { states })`), its grid uses multiples of 3, the
form has its fields, and the card is registered once. pytest: the module's URL is in Home
Assistant's extra module URLs with the entry and gone after unloading. The starter card
(`frontend/src/cards/status-card.ts`) has both.

`mise run dev:card` (with the dev feature) saves every card of the integration, with its stub
configuration, on a dashboard of the dev Home Assistant (`/dev-cards`, in a masonry and a
sections view), takes screenshots in light and dark (`.dev/screenshots/cards/`), and fails when
a card is not in the card picker, does not render, or shows Home Assistant's error card.

<!-- agents -->
- Cards (`cards` feature): each card extends `KitCard` from `frontend/src/kit/kit-card.ts`
  (static `grid`, `cardSize`, `assertConfig`, `getStubConfig`, `getConfigForm()` with
  `configForm(schema, TEXTS)`; `renderContent()`, `header()`, `firstHass()`, `callWS()`), in
  `frontend/src/cards/<name>-card.ts`; `frontend/src/<domain>-cards.ts` only registers them
  with `registerCard({ type, element, name, ... })`. Custom editors load with `import()`.
- A card's tag is `<domain>-<name>-card` and never changes after a release (dashboards store
  `custom:<tag>`). The card's container is Home Assistant's `<ha-card>` (KitCard draws it).
- The module loads on every page through `async_setup_cards(hass, FRONTEND)` in
  `async_setup_entry` and `async_remove_cards` in `async_unload_entry` (`_kit/cards.py`);
  never write Lovelace resources.
- Columns in multiples of 3; Home Assistant's theme variables; `mise run dev:card` after a card
  changes.
<!-- /agents -->
