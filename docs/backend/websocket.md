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

A subscription with `access=Need(...)` ends when the user loses the grant. The panel gets the
refusal, `exceptions.not_allowed`, as an error on the subscription, and no more events.

## Trying it

`mise run dev:panel` opens the panel in the dev Home Assistant, and the panel calls its commands.

To test a new command, start from `test_info_command` in `tests/test_panel.py`, which a new component with a panel has,
which a component with a panel has.

<!-- agents -->
- `_kit/websocket.py`: `@command(schema, admin=..., access=...)` makes a command from an async
  handler and its probatio schema, which holds `"type"`.
- `@command` replaces Home Assistant's three decorators per command
  (`websocket_command`, `async_response`, `require_admin`). Its handlers are typed for
  `mypy --strict`.
- An error raised in a handler is sent to the panel by Home Assistant: a `HomeAssistantError`
  with its translated message.
- `@subscription(schema, access=...)`: the handler gets `send(data)` and returns how to stop.
- When the browser went away while a subscription's handler was still setting up, the kit calls
  the returned stop function at once.
- With `access=`, a subscription's grant is checked when the panel subscribes and again after
  every change of the grants or of who they reach (`access.async_listen`). That covers a grant
  changed, a user made an admin or no longer one, and a person linked to another user.
- A subscription whose grant no longer passes ends with the refusal (`exceptions.not_allowed`)
  sent as an error, then stops.
- `async_register` registers the commands in `async_setup`.
- With a panel, `websocket_api` is in the manifest's dependencies. With cards only, `frontend`
  brings it. A component with neither lists `websocket_api` itself.
- A new component's `websocket.py` (with a panel) has one command, `<domain>/info`, registered from
  `__init__.py` by `async_register_commands`. `tests/test_panel.py` tests it in
  `test_info_command`.
<!-- /agents -->
