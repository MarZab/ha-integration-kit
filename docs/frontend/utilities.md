---
title: Frontend utilities
feature: panel
---

# Frontend utilities

The smaller parts of the panel kit, for the edges every panel meets. They are in
`frontend/src/kit/` and exported from its `index.ts`, except `fillTheme`, which is imported from
`./kit/ha-theme.js`.

## Fields

Source: [frontend/src/kit/fields.ts][] · tests: [frontend/test/kit/fields.test.ts][]

An empty `wa-input`'s value is `null`, not `""`. Read field events through the helpers instead:

```ts
html`<wa-input label="Name" .value=${this.name}
  @input=${(ev: Event) => (this.name = valueOf(ev))}></wa-input>
<wa-select label="Shelf" .value=${this.shelf}
  @change=${(ev: Event) => (this.shelf = valueOf(ev))}>${options(SHELVES)}</wa-select>
<ha-switch @change=${(ev: Event) => (this.open = checkedOf(ev))}></ha-switch>`;
```

| Helper | What it gives |
|---|---|
| `valueOf(ev)` | the value of the field the event came from, `""` when empty |
| `checkedOf(ev)` | whether a checkbox or switch is on |
| `options(list)` | the `<wa-option>`s of a list of `{ value, label, disabled? }` |
| `Field` | the type of a field, with `value` and `updateComplete` |

Import the elements themselves as usual. `options()` needs `wa-select` and `wa-option`.

## Theme variables

Source: [frontend/src/kit/theme-controller.ts][], [frontend/src/kit/ha-theme.ts][] · tests:
[frontend/test/kit/theme-controller.test.ts][]

`ThemeController` sets on an element the theme variables the page lacks, as `KitPanel` does:
[dark mode and phones](panel.md#dark-mode-and-phones). `fillTheme()` does it once for any
element, without the per-page cache.

## Dates and times

Source: [frontend/src/kit/dates.ts][] · tests: [frontend/test/kit/dates.test.ts][]

Dates are `"YYYY-MM-DD"` strings. `loc(this.hass)` reads how the user's profile wants them shown:

```ts
const l = loc(this.hass);
formatDate(today(l.timeZone), l, { weekday: "short" });   // "Fri, 4 Dec"
formatTime(entry.start, l);                               // "14:05" or "2:05 PM"
formatDateNumeric("2026-12-04", l);                       // "4. 12. 2026" or "2026/12/4"
weekStart("2026-12-04", l.firstDay);                      // Monday 30 Nov, or Sunday 29 Nov
```

| The profile sets | Used by |
|---|---|
| the time zone: Home Assistant's, or the browser's | `today()`, `formatTime()` |
| the language | every `format…()` |
| a 12 or 24 hour clock | `formatTime()` |
| the week's first day | `weekStart()`, through `l.firstDay` |
| the order of numeric dates | `formatDateNumeric()` |

## Texts

Source: [frontend/src/kit/i18n.ts][] · tests: [frontend/test/kit/i18n.test.ts][]

`translator()` picks the user's language. It falls back to English for each missing key. It
knows each language's plural forms, such as `clicks_one` and `clicks_few`:

```ts
const t = translator(TEXTS, language(this.hass));
t("clicks", { count: 3 });
```

## Styles

Source: [frontend/src/kit/styles.ts][]

Shared styles on Home Assistant's theme variables, so a panel follows light and dark themes
without colours of its own:

| Style | What it styles |
|---|---|
| `cardStyles` | `.card`, a surface like Home Assistant's cards |
| `buttonStyles` | `button.primary` and `button.plain`, in the theme's colours, where a plain `<button>` fits better than `<ha-button>` |

## Test helpers

Source: [frontend/test/kit/fake-hass.ts][]

Frontend tests run in Vitest with happy-dom, in `frontend/test/`:

| Helper | What it does |
|---|---|
| `fakeHass()` | answers `callWS` by message type |
| `mount()` | puts an element in the page, with a fake `hass` |
| `settle()` | waits until the element has rendered |

<!-- agents -->
- Dates go through `dates.ts`. `loc(hass)` follows the user's profile: time zone, 12 or 24 hours,
  `firstDay` for `weekStart`, the order for `formatDateNumeric`.
- Texts go through `translator()` from `i18n.ts`, with English as the fallback for each key and
  each language's plural forms (`clicks_one`, `clicks_two`, `clicks_few`, ...).
- Shared looks are in `styles.ts`: `cardStyles` and `buttonStyles`.
- Field events go through `fields.ts`: `valueOf(ev)`, `checkedOf(ev)`, and `options(list)` for a
  `wa-select`.
- `ev.target.value` is `null` for an empty `wa-input`; `valueOf(ev)` gives `""`.
- `fillTheme()` (`ha-theme.ts`) sets the lacking theme variables once on any element, without
  `ThemeController`'s per-page cache.
- Buttons, fields, menus and dialogs are Web Awesome elements and Home Assistant's `ha-*`
  versions of them (see the panel page and `Elements`).
- Frontend tests are in `frontend/test/` (Vitest, happy-dom), using `fakeHass()`, `mount()` and
  `settle()` from `frontend/test/kit/`.
<!-- /agents -->
