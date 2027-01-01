---
title: Frontend utilities
feature: frontend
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
[dark mode](panel.md#dark-mode). `fillTheme()` does it once for any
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

## Uploads

Source: [frontend/src/kit/upload.ts][] · tests: [frontend/test/kit/upload.test.ts][]

`upload()` sends a file to a [view](../backend/http.md#uploads) of the integration and gives the
JSON it answers, or `undefined` when it answers nothing:

```ts
try {
  const { id } = await upload<{ id: string }>(this.hass!, `/api/pantry/photo?jam=${jam}`, file);
} catch (err) {
  this.showError(err);   // in the user's language, or Home Assistant's own reason
}
```

Give it the file itself, or a `FormData` with the file and other fields. It fails with an
`UploadError`, whose `why` says what happened:

| `why` | What happened | `message` |
|---|---|---|
| `lost` | no answer came. The file may have arrived, so sending it again must be harmless | the kit's |
| `refused` | Home Assistant said no | the view's, with the error's `code` and `placeholders` |
| `blocked` | something else answered, such as a proxy with a size limit of its own | the kit's, with the `status` |

It does not try again and shows no progress: the browser's `fetch()` reports none.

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
| `fakeHass()` | answers `callWS` by message type; `hass.subscribed` lists the running subscriptions and `hass.push(type, data)` sends them an event |
| `mount()` | puts an element in the page, with a fake `hass` |
| `settle()` | waits until the element has rendered |

<!-- agents -->
- The kit's `ha-*` elements: `button`, `icon-button`, `switch`, `checkbox`, `slider`, `input`,
  `select`, `dropdown(-item)`, `tab-group(-tab)`, `dialog(-footer)`,
  `adaptive-dialog`, `bottom-sheet`, `split-panel`, `tooltip`.
- A kit `ha-*` element is imported from `./kit/ha/<name>.js` without `ha-`: `<ha-button>` from
  `./kit/ha/button.js`. Use it where the kit has one.
- Every other element is Web Awesome's (`<wa-select>`), imported one by one from
  `@home-assistant/webawesome/dist/components/<name>/<name>.js`.
- Native `<input>` is not used. A native `<button>` takes `buttonStyles`.
- `ha-select` does not set its own `value`: on `selected`, set `.value` from `ev.detail.value`.
- `ha-dropdown` fires Web Awesome's `wa-select`; the chosen `<ha-dropdown-item>` is
  `ev.detail.item`.
- `ha-dialog` opens with `open`. On `closed` set the bound `open` back to `false`, or the dialog
  does not open again.
- A message such as "Deleted", with or without Undo, is `this.showToast({ text, action, error })` on
  a `KitPanel`, or `showToast(this, {...})` from `./kit/toast.js`. Not Home Assistant's
  `hass-notification`: with an `ha-dialog` open its buttons do not respond.
- The build renames every `wa-*` and kit `ha-*` element to the integration's own name
  (`<pantry-ha-button>` in `pantry`): write the plain tag names, literally.
- `"wa-" + name` and a name right after `${...}` are not renamed. The build fails when a plain name
  is left in a tag, a lookup (`querySelector`) or a registration.
- Events keep their names (`@wa-show`), and so do Home Assistant's other `ha-*` elements
  (`ha-card`, `ha-menu-button`). Tests use the plain names.
- Styles go in `css` blocks, where names are renamed. In plain-string CSS (`unsafeCSS(TEXT)`, a
  `<style>`'s text) they are not, and the build warns: select by class there.
- Icons are `@mdi/js` paths: `<wa-icon .path=${mdiX}>`, with `wa-icon` imported as Web Awesome's.
  Icon names as strings are not used.
- Colours come from Home Assistant's theme variables (`var(--primary-text-color)`) and
  `cardStyles` / `buttonStyles` from `styles.ts`.
- A Lit element that is not a `KitPanel` or `KitCard` gets the theme variables an older or newer
  Home Assistant lacks with `new ThemeController(this, () => this.hass?.themes)`.
- In `dates.ts` a date is a `"YYYY-MM-DD"` string (`formatDate(date, this.loc)`), not a `Date`;
  only an instant (`formatDateTime`) takes a `Date`.
- Dates go through `dates.ts`: `loc(hass)` follows the user's profile (time zone, 12 or 24 hours,
  `firstDay` for `weekStart`, the order for `formatDateNumeric`).
- Texts go through `translator()` from `i18n.ts`: English is the fallback for each key, and plural
  forms are keys (`clicks_one`, `clicks_few`, ...).
- A file is sent with `upload(hass, path, fileOrForm)` from `upload.ts`, not `fetchWithAuth`: its
  `UploadError` has a `message` to show and `why` (`lost`, `refused`, `blocked`).
- An empty `wa-input`'s `value` is `null`: read field events with `valueOf(ev)` (gives `""`) and
  `checkedOf(ev)` from `fields.ts`.
- Each `frontend/src/*.ts` is built into a module of its own: shared code goes in a subfolder
  (`frontend/src/pantry/`).
- `custom_components/<domain>/frontend/` is the build's output, emptied on every build and not
  committed. Static files go in `frontend/public/`, copied as they are.
- A built file's URL comes from `module_url()` (`_kit/frontend.py`). `unversioned=True` also serves
  the files uncached at `/<domain>_static/<file>`, a URL that stays the same.
- `async_serve_frontend` and `async_setup_cards` raise `FrontendMissing` when the build is missing;
  `async_setup_entry` turns it into a `ConfigEntryError` (`exceptions.frontend_missing`).
- The frontend tasks run `npm install` when `package-lock.json` is missing or behind
  `package.json`; commit the changed lock. CI runs `npm ci` and fails when the two disagree.
- Frontend tests are in `frontend/test/` (Vitest, happy-dom), with `fakeHass()`, `mount()` and
  `settle()` from `frontend/test/kit/`.
- A test of live updates reads `hass.subscribed` and sends an event with
  `hass.push("<domain>/subscribe", data)`.
<!-- /agents -->
