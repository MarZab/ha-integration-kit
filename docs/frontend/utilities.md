---
title: Frontend utilities
feature: panel
---

# Frontend utilities

The smaller parts of the panel kit, all in `frontend/src/kit/` and exported from its
`index.ts`.

Buttons, fields, menus and dialogs are Web Awesome elements and Home Assistant's own
`ha-*` versions of them: [the panel](panel.md#web-awesome-elements), with every element on
[Elements](elements.md).

## Fields

Source: [frontend/src/kit/fields.ts][] · tests: [frontend/test/kit/fields.test.ts][]

Web Awesome's fields have a few edges: an empty `wa-input`'s value is `null`, not `""`, and a
select's options are elements. The helpers take care of them:

```ts
html`<wa-input label="Name" .value=${this.name}
  @input=${(ev: Event) => (this.name = valueOf(ev))}></wa-input>
<wa-select label="Shelf" .value=${this.shelf}
  @change=${(ev: Event) => (this.shelf = valueOf(ev))}>${options(SHELVES)}</wa-select>
<ha-switch @change=${(ev: Event) => (this.open = checkedOf(ev))}></ha-switch>`;
```

`valueOf(ev)` is the value of the field the event came from (`""` when empty), `checkedOf(ev)`
whether a checkbox or switch is on, `options(list)` the `<wa-option>`s of `{ value, label,
disabled? }`, and `Field` the type of a field (`value`, `updateComplete`). Import the elements
themselves as usual (`wa-select` and `wa-option` for `options()`).

## Theme variables

Source: [frontend/src/kit/theme-controller.ts][], [frontend/src/kit/ha-theme.ts][] · tests:
[frontend/test/kit/theme-controller.test.ts][]

`ThemeController` sets on an element the theme variables the page lacks, as `KitPanel` does:
[dark mode and phones](panel.md#dark-mode-and-phones). `fillTheme()` does it once for any
element, without the per-page cache.

## Dates and times

Source: [frontend/src/kit/dates.ts][] · tests: [frontend/test/kit/dates.test.ts][]

Dates are `"YYYY-MM-DD"` strings in Home Assistant's time zone (or the browser's, when the
user's profile says so), shown as the profile asks: language, 12 or 24 hour clock, the week's
first day and the order of numeric dates:

```ts
const l = loc(this.hass);
formatDate(today(l.timeZone), l, { weekday: "short" });   // "Fri, 4 Dec"
formatTime(entry.start, l);                               // "14:05" or "2:05 PM"
formatDateNumeric("2026-12-04", l);                       // "4. 12. 2026" or "2026/12/4"
weekStart("2026-12-04", l.firstDay);                      // Monday 30 Nov, or Sunday 29 Nov
```

## Texts

Source: [frontend/src/kit/i18n.ts][] · tests: [frontend/test/kit/i18n.test.ts][]

`translator()` picks the user's language, falls back to English per key, and knows each
language's plural forms (`clicks_one`, `clicks_two`, `clicks_few`, ...):

```ts
const t = translator(TEXTS, language(this.hass));
t("clicks", { count: 3 });
```

## Styles

Source: [frontend/src/kit/styles.ts][]

`cardStyles` and `buttonStyles` on Home Assistant's theme variables, so a panel follows light
and dark themes without colours of its own.

## Test helpers

Source: [frontend/test/kit/fake-hass.ts][]

`fakeHass()` answers `callWS` by message type, `mount()` puts an element in the page with it, and
`settle()` waits until it has rendered (Vitest in happy-dom, `frontend/test/`).

<!-- agents -->
- Dates go through `dates.ts` (`loc(hass)` follows the user's profile: time zone, 12/24 hours,
  `firstDay` for `weekStart`, `formatDateNumeric`), texts through `translator()` from
  `i18n.ts`, shared looks
  through `styles.ts`.
- Field events through `fields.ts`: `valueOf(ev)` (never `ev.target.value`, which is `null` for
  an empty `wa-input`), `checkedOf(ev)`, `options(list)` for a `wa-select`.
- Frontend tests are in `frontend/test/` (Vitest, happy-dom), using `fakeHass()`, `mount()` and
  `settle()` from `frontend/test/kit/`.
<!-- /agents -->
