---
title: Frontend utilities
feature: panel
---

# Frontend utilities

The smaller parts of the panel kit, all in `frontend/src/kit/` and exported from its
`index.ts`.

## Home Assistant's elements

Source: [frontend/src/kit/ui.ts][], [frontend/src/kit/elements.ts][], [frontend/src/kit/controls.ts][] ·
tests: [frontend/test/kit/ui.test.ts][]

Home Assistant's buttons, fields and dialogs are web components, and in an html`` template
nothing checks their properties: a misspelt `.lable` or a number for `.value` fails silently in
the browser. The kit puts each behind a typed function, called like a React component:

```ts
import { Button, Input, Select, Switch } from "./kit/index.js";

html`${Select({ label: "Shelf", value: this.shelf, options, onChange: (v) => (this.shelf = v) })}
     ${Input({ label: "Name", value: this.name, onInput: (v) => (this.name = v) })}
     ${Switch({ checked: this.shown, onChange: (on) => (this.shown = on) }, "Shown")}
     ${Button({ variant: "primary", disabled: !this.dirty, onClick: () => this.save() }, "Save")}`;
```

![Select and Button in a panel: Home Assistant's own select and buttons](../assets/controls.png)

| Function | Home Assistant's element |
|---|---|
| `Button`, `IconButton` | `ha-button`, `ha-icon-button` |
| `Select` | `ha-select` |
| `Input`, `Textarea` | `ha-input`, `ha-textarea` |
| `Switch`, `Checkbox` | `ha-switch`, `ha-checkbox` |
| `Dialog`, `Alert` | `ha-dialog`, `ha-alert` |
| `Icon` | `ha-svg-icon`, `ha-icon` |

Underneath is a small element that draws Home Assistant's element once the page has it, and a
native one in Vitest, so the same panel code is tested without Home Assistant. Events arrive as
plain values (`onChange(value)`), not events to dig in. The elements are registered under the
integration's own names (`pantry-kit-button`, so two integrations' kits never clash): use the
functions, never the tag names. Each element has the class `kit-<name>` (`kit-input`,
`kit-button`) besides the `class` you give, so CSS and `querySelector` use `.kit-input.tag`.

!!! when "When to use it"
    **Use it** for every button, field, choice and dialog in a panel.

    **Not for** the panel's own structure (calendar days, list rows, tabs): plain elements
    with the panel's CSS.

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
- Buttons, fields, choices, dialogs and alerts are the typed functions in `ui.ts` (`Button`,
  `IconButton`, `Select`, `Input`, `Textarea`, `Switch`, `Checkbox`, `Dialog`, `Alert`, `Icon`):
  Home Assistant's own elements in a panel, native in tests. Not native `<button>`/`<input>`,
  and never a kit element by tag name: each kit element has its function (`GrantEditor` too),
  and the tags carry the integration's domain (`<domain>-kit-button`): select them by class
  (`.kit-input.tag`, each has `kit-<name>` besides the `class` given).
- Dates go through `dates.ts` (`loc(hass)` follows the user's profile: time zone, 12/24 hours,
  `firstDay` for `weekStart`, `formatDateNumeric`), texts through `translator()` from
  `i18n.ts`, shared looks
  through `styles.ts`.
- Frontend tests are in `frontend/test/` (Vitest, happy-dom), using `fakeHass()`, `mount()` and
  `settle()` from `frontend/test/kit/`.
<!-- /agents -->
