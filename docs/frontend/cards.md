---
title: Dashboard cards
feature: cards
---

# Dashboard cards

Source: [frontend/src/kit/kit-card.ts][], [_kit/cards.py][], [_kit/frontend.py][] · tests:
[frontend/test/kit/kit-card.test.ts][], [tests/kit/test_cards.py][]

Put the integration's data on the dashboards people already use. You write what the card
shows. The kit makes it behave like Home Assistant's own cards, from the card picker to the
editor.

![Shelf cards on a dashboard](../assets/card.png){ .shot }
![The same cards in dark mode](../assets/card-dark.png){ .shot }

!!! when "When to use it"
    **Use it** when people want the integration's things on their dashboards, such as the jars
    on a shelf.

    **Not for** what an entity already shows well: Home Assistant's own cards show entities.

## A card

A shelf card shows the jars on one shelf. It extends `KitCard` and fills in what the
card shows:

```ts
--8<-- "examples/pantry/frontend/src/cards/shelf-card.ts:content"
```

`KitCard` draws Home Assistant's `<ha-card>` around what you write:

| You write | What it is for |
|---|---|
| `renderContent()` | what the card shows, drawn every time it changes |
| `header()` | the card's title; none by default |
| `firstHass()` | loading the card's data, once Home Assistant is connected |
| `assertConfig(config)` | refusing a configuration the card cannot use |
| `getStubConfig(hass)` | the configuration of a card just added from the card picker |

An error from `callWS()` in `firstHass()` shows inside the card, so a failed load never leaves
it empty. In a click handler, catch it and call `this.showError(err)`.

`this.subscribe(msg, onData)` gives a card live updates, as in a
[panel](panel.md#live-updates). It stops while the card is off the page, such as on another view.

`assertConfig` and `getStubConfig` are static. `getStubConfig` may be `async`, such as to ask
the integration for the first of its things:

```ts
--8<-- "examples/pantry/frontend/src/cards/shelf-card.ts:config"
```

## In the card picker

The cards' module, `frontend/src/<domain>-cards.ts`, only registers them. Home Assistant loads
it on every page, so it stays small. A card imports the elements it uses itself:

```ts
--8<-- "examples/pantry/frontend/src/pantry-cards.ts:register"
```

`registerCard` puts the card in the card picker. With `preview: true` the picker also draws the
card, from its stub configuration:

![The card picker, searched for the integration: the shelf card with its preview](../assets/card-picker.png)

!!! warning "The tag is permanent"
    A dashboard stores the card as `type: custom:pantry-shelf-card`. Renaming the tag after a
    release breaks every dashboard that has the card. Name it `<domain>-<name>-card`.

## Size

Home Assistant has two dashboard layouts, and a card tells each how big it is:

```ts
--8<-- "examples/pantry/frontend/src/cards/shelf-card.ts:size"
```

| Field | Layout | Meaning |
|---|---|---|
| `grid.columns` | sections | the default width, out of 12 columns: a multiple of 3 |
| `grid.rows` | sections | the default height, in rows of 56px |
| no `grid.rows` | sections | the card takes its own height |
| `grid.min_rows`, `grid.max_rows` | sections | how far the user can drag the height |
| `grid.min_columns`, `grid.max_columns` | sections | how far the user can drag the width |
| `cardSize` | masonry | the height, in rows of 50px |

## The editor

`getConfigForm()` lists the card's fields. Home Assistant draws the editor from them. Each
field has a [selector](https://www.home-assistant.io/docs/blueprint/selectors/), as in
automations:

```ts
--8<-- "examples/pantry/frontend/src/cards/shelf-card.ts:form"
```

![The shelf card's editor: the shelf and title fields, with the card's preview](../assets/card-editor.png)

The texts you pass label the fields, in the user's language:

| Text | Where it shows |
|---|---|
| `<field>` | the field's label |
| `<field>_helper` | the line under the field |

A field without a text gets Home Assistant's own label when there is one, as for `entity`. A
configuration that `assertConfig` refuses opens in the YAML editor instead of the form.

For an editor a form cannot draw, define `static async getConfigElement()` and load your
editor element there with `import()`.

## Trying it

`mise run dev:card` puts each card on a dashboard of the dev Home Assistant. It fails when a
card does not render. Screenshots of the dashboard are saved in `.dev/screenshots/cards/`.

To test a new card, start from the tests of the card a new component has, in `frontend/test/cards/`. A fake Home
Assistant answers the card's `callWS()` calls:

```ts
const card = document.createElement("pantry-shelf-card") as ShelfCard;
card.setConfig({ type: "custom:pantry-shelf-card", shelf: "jams" });
const hass = fakeHass({ "pantry/jars": () => ({ name: "Jams", jars: [] }) });
card.hass = hass;
document.body.append(card);
await settle(card);                         // firstHass() has run
expect(hass.calls).toEqual([{ type: "pantry/jars", shelf: "jams" }]);
```

<!-- agents -->
- Each card is a `KitCard` in `frontend/src/cards/<name>-card.ts`; `frontend/src/<domain>-cards.ts`
  only registers the cards, with `registerCard()`.
- `KitCard` has `firstHass()`, `callWS()`, `showError()` and `subscribe()` as `KitPanel` does; live
  updates use `this.subscribe()`, not `hass.connection.subscribeMessage`.
- Home Assistant loads the cards module on every page: keep what `<domain>-cards.ts` imports small
  and load a large part with `import()` when a card needs it.
- A card's tag is `<domain>-<name>-card` and the build does not rename it. It never changes after
  a release: dashboards store `custom:<tag>`.
- The editor comes from `getConfigForm()` with `configForm(schema, TEXTS)`. A custom editor
  (`<tag>-editor`) is loaded with `import()` in `static async getConfigElement()`.
- `__init__.py` calls `async_setup_cards` in `async_setup_entry` and `async_remove_cards` in
  `async_unload_entry`, with the `Panel` or `Frontend(domain=DOMAIN)`. No Lovelace resources.
- A dashboard cast to a Chromecast shows the cards as missing: the Cast receiver does not load them.
- Grid columns are multiples of 3 (a sections view has 12).
- `mise run dev:card` puts each card, with its `getStubConfig()`, on the dashboard `/dev-cards`;
  it fails when a card is not defined, shows Home Assistant's error card or logs an error.
<!-- /agents -->
