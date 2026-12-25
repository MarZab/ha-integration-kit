---
title: Phones
feature: frontend
---

# Phones

Source: [frontend/src/kit/kit-panel.ts][], [frontend/src/kit/keyboard.ts][],
[frontend/src/kit/swipe-row.ts][], [frontend/src/kit/hold.ts][] · tests:
[frontend/test/kit/keyboard.test.ts][], [frontend/test/kit/swipe-row.test.ts][],
[frontend/test/kit/hold.test.ts][]

Many people open a panel on their phone, in Home Assistant's app. These parts make it feel at home
there, on iOS and on Android.

On Android they have only been tried in Chromium with a simulated touch screen and keyboard, not on
a phone. If something is off there, please [open an issue](https://github.com/MarZab/ha-integration-kit/issues).

## Filling the screen

By default a panel scrolls as a page, toolbar and all. One with a bar at the bottom, a map or a
calendar fills the screen instead, and scrolls inside itself:

```ts
static fill = true;
```

The panel is then as high as the window. The toolbar and the tabs stay, and what `renderContent()`
gives scrolls. The page does not bounce, and pulling down does not reload it.

It also reaches the edges of the screen, where a phone has its notch and its home bar. The kit's
toolbar, tabs and content keep clear of them, and so does a row at the bottom, which stays there:

```ts
protected renderBottom() {
  return html`<ha-button @click=${this.add}>Add a jar</ha-button>`;
}
```

A panel with a layout of its own, in `render()`, keeps its bars clear with `--kit-inset-top`,
`--kit-inset-right`, `--kit-inset-bottom` and `--kit-inset-left`, such as
`padding-bottom: var(--kit-inset-bottom, 0px)`. They are 0 in a panel that does not fill the screen.

## Dialogs at the bottom

`<ha-adaptive-dialog>` is a dialog on a large screen and a sheet at the bottom of a small one, near
the thumb. Swiping it down closes it. It takes what `<ha-dialog>` takes, with two exceptions: content in
`slot="header"` shows only in the sheet, and the sheet does not focus a field with `autofocus`.

```ts
import "./kit/ha/adaptive-dialog.js";
import "./kit/ha/dialog-footer.js";

html`<ha-adaptive-dialog header-title="Plum jam" .open=${this.open} @closed=${() => (this.open = false)}>
  ...
  <ha-dialog-footer slot="footer">
    <ha-button slot="primaryAction" @click=${this.save}>Save</ha-button>
  </ha-dialog-footer>
</ha-adaptive-dialog>`;
```

| Element | When |
|---|---|
| `<ha-adaptive-dialog>` | most dialogs: details, a short form, a choice |
| `<ha-dialog>` | a long form; on a phone it fills the screen |
| `<ha-bottom-sheet>` | something that is a sheet on every screen; it has no header |

`prevent-scrim-close` keeps a sheet with unsaved input from closing by a swipe, a tap outside or
Escape. Its own buttons still close it, so to ask first, give it one that opens the question. All three
are Home Assistant's own, on [Elements](elements.md).

## The keyboard

The keyboard of iOS and of newer Android browsers covers the bottom of the page without making it
smaller. A `KitPanel` makes room by itself: while someone types in it, `--safe-area-inset-bottom` is
what the keyboard covers. Dialogs, sheets and toasts keep clear of that already, and so does a bar with
`--kit-inset-bottom`.

Another Lit element, such as a card with a dialog, gets the same with a controller:

```ts
private keyboard = new KeyboardController(this);
```

Safari on iOS can zoom in when a field with text smaller than 16px gets the focus, and while zoomed in
the kit makes no room. Give fields of your own at least 16px.

## Swiping a row for its actions

`swipeRow()` puts buttons beside a row of a list. Swiping the row to the left shows them, and a tap on
one runs it. Draw the list with `repeat()` and a key. With `map()`, a row that is open when its item
goes stays open over the next one:

```ts
import { repeat } from "lit/directives/repeat.js";

html`${repeat(this.jars, (jar) => jar.id, (jar) => swipeRow(
  html`<div class="jar">${jar.name} ${this.menu(jar)}</div>`,
  [
    { label: "Used", path: mdiCheck, run: () => this.use(jar) },
    { label: "Delete", path: mdiDelete, danger: true, run: () => this.delete(jar) },
  ],
))}`;
```

| Field | What it is |
|---|---|
| `label` | the button's text |
| `path` | an icon above it, from `@mdi/js` |
| `danger` | the error colour, for what takes something away |
| `run` | what a tap does |

Swiping alone never does anything, as it happens by accident. One row is open at a time, and a tap
elsewhere closes it.

!!! warning "Never the only way"
    Nothing shows that a row can be swiped, least of all to someone with a keyboard or a screen reader.
    Put the same actions in a menu in the row, or on the page the row opens.

## A long press

Safari on iOS has no event for a long press, and Android's opens the browser's own menu. `hold()`
follows a press from its `pointerdown`. Import it from its own file, not from `./kit/index.js`:

```ts
import { hold } from "./kit/hold.js";

html`<li class="jar" @pointerdown=${(ev: PointerEvent) =>
  hold(ev, { onHold: () => this.openMenu(jar) })}>...</li>`;
```

| Option | What it is |
|---|---|
| `onHold` | the finger stayed put |
| `onMove` | the held finger moved: a drag |
| `onEnd` | it was lifted (`true`), or the browser took the touch away (`false`): undo the drag then |
| `delay` | how long until it holds, in milliseconds; 450 by default |

A tap and a scroll stay what they are. A mouse is left alone: it has a right button, so listen for
`contextmenu` too. What can be held needs these styles, or iOS selects its text and shows a menu of
its own:

```css
.jar { -webkit-touch-callout: none; -webkit-user-select: none; user-select: none; }
```

<!-- agents -->
- `static fill = true`: the panel fills the window and scrolls inside itself, for one with a bar at
  the bottom (`renderBottom()`). Not a height, `100dvh`, negative margins or `overscroll-behavior` by hand.
- Bars in a `render()` of its own have `var(--kit-inset-bottom, 0px)` (`-top`, `-left`, `-right`) in their
  padding, not `--safe-area-inset-*`, which count twice in a panel that does not fill the screen.
- A dialog is an `ha-adaptive-dialog` (a bottom sheet on a phone), a long form an `ha-dialog`. A sheet
  is not built by hand. On `closed` set the bound `open` back to `false`.
- A `KitPanel` keeps its sheets, dialogs and bars above the phone's keyboard; another element does
  with `new KeyboardController(this)`. A native field's text is at least
  16px, or Safari on iOS can zoom in.
- `swipeRow(row, actions)` for actions beside a list's row, in a `repeat()` with a key: with `map()` an
  open row can end up over another item. The same actions are in a menu too.
- `hold(ev, { onHold })` from `./kit/hold.js`, on `pointerdown`, for a long press, with `-webkit-touch-callout: none` and
  `user-select: none` on what is held. Not a timer of your own, nor `contextmenu` alone: iOS has none.
<!-- /agents -->
