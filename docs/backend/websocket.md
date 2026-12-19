---
title: WebSocket commands
feature: websocket
---

# WebSocket commands

Source: [_kit/websocket.py][] · tests: [tests/kit/test_websocket.py][] · feature `websocket`, which
the panel brings

A panel or a card asks its integration for data over Home Assistant's WebSocket connection. You
write one handler per command, with one decorator. An error you raise reaches the panel with its
translated message.

!!! when "When to use it"
    **Use it** for everything a panel or a card asks for.

    **Not for** what automations, scripts or other apps call: that is an
    [action](actions.md).

## A command

A shelf card asks for the jars on one shelf. The command's schema names its type and its
fields, and the handler sends the answer:

```python
--8<-- "examples/pantry/custom_components/pantry/websocket.py:command"
```

Register every command in `async_setup`. Without a panel, a new component has none: add one as
[actions](actions.md) describes.

```python
--8<-- "examples/pantry/custom_components/pantry/websocket.py:register"
```

The card calls it with `callWS()`:

```ts
const result = await this.callWS<{ name: string | null; jars: Jar[] }>({
  type: "pantry/jars",
  shelf: this.config!.shelf,
});
```

## Who may call it

| Argument | Who may call |
|---|---|
| `admin=True` | only admins: for commands that change files or settings |
| `access=Need(...)` | only someone with a [grant](grants.md) |

## Live updates

When one person adds a jar, every other open panel should show it. A subscription keeps a
channel open. Its handler gets `send(data)` and returns how to stop:

```python
@subscription({probatio.Required("type"): f"{DOMAIN}/subscribe"})
async def ws_subscribe(hass, connection, msg, send: Send) -> CALLBACK_TYPE:
    @callback
    def changed() -> None:
        send({"changed": True})

    return async_dispatcher_connect(hass, SIGNAL_CHANGED, changed)
```

Home Assistant calls the returned function when the panel unsubscribes or the browser goes away.
Nothing is left listening.

The handler may call `send` before it returns, to send what there is now. The kit sends that
after the result, which is when the panel starts taking events.

A subscription with `access=Need(...)` ends when the user loses the grant. The panel gets the
refusal, `exceptions.not_allowed`, as an error on the subscription, and no more events.

## Trying it

`mise run dev:panel` opens the panel in the dev Home Assistant, and the panel calls its commands.

To test a new command, start from `test_info_command` in `tests/test_panel.py`, which a new
component with a panel has.

<!-- agents -->
- `_kit/websocket.py`: `@command` and `@subscription` make panel commands from an async handler and
  its probatio schema (with `"type"`); `async_register` registers them in `async_setup`.
- Never name a schema field `id`: Home Assistant extends its message schema with the command's, so
  the field replaces the message's own `id`.
- `@subscription` takes `admin=` and `access=` like `@command`; type its `send` with `Send` from
  `_kit/websocket.py`.
- A subscription's handler returns how to stop; a first snapshot it sends while setting up reaches
  the panel after the result.
- With `access=`, a subscription's grant is checked again after every grant or reach change; when
  it fails, the refusal is sent as an error and the subscription stops.
- The feature needs `websocket_api` in the manifest's dependencies: `mise run kit:update` adds it,
  and a kit test fails without it.
- A new component with a panel has `websocket.py` with `<domain>/info`, registered by
  `async_register_commands` in `__init__.py` and tested in `tests/test_panel.py`.
<!-- /agents -->
