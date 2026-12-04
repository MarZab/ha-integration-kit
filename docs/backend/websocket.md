---
title: WebSocket commands
---

# WebSocket commands

Source: [_kit/websocket.py][] · tests: [tests/kit/test_websocket.py][]

A panel talks to its integration over Home Assistant's WebSocket connection: the panel sends
`{"type": "pantry/shelves"}`, the integration answers. Home Assistant's own API for this takes
three decorators per command, untyped handlers, and leaves you to turn errors into something the
panel can show. `_kit/websocket.py` makes it one decorator, typed for `mypy --strict`, and an
error you raise reaches the panel with its translated message.

!!! when "When to use it"
    **Use it** for everything a panel asks for.

    **Not for** what automations, scripts or other apps call: that is an
    [action](actions.md).

## A command

For example, a panel that lists shelves of jars:

```python
@command({probatio.Required("type"): f"{DOMAIN}/shelves"})
async def ws_shelves(hass, connection, msg) -> None:
    shelves = await store.async_shelves()
    connection.send_result(msg["id"], {"shelves": shelves})


async_register(hass, ws_shelves)        # in async_setup
```

In the panel, `KitPanel` calls it:

```ts
const { shelves } = await this.callWS<{ shelves: Shelf[] }>({ type: "pantry/shelves" });
```

`admin=True` refuses anyone who is not an admin: for commands that change files or settings. `access=Need(...)` refuses anyone without a [grant](grants.md).

## Live updates

When one person adds a jar, every other open panel should show it. A subscription keeps a
channel open: the handler gets `send(data)` and returns how to stop:

```python
@subscription({probatio.Required("type"): f"{DOMAIN}/subscribe"})
async def ws_subscribe(hass, connection, msg, send: Send) -> CALLBACK_TYPE:
    @callback
    def changed() -> None:
        send({"changed": True})

    return async_dispatcher_connect(hass, SIGNAL_CHANGED, changed)
```

Home Assistant calls the returned function when the panel unsubscribes or the browser goes
away, so nothing is left listening.

<!-- agents -->
- `_kit/websocket.py`: `@command(schema, admin=..., access=...)`, `@subscription(schema)` (live
  updates: the handler gets `send(data)` and returns how to stop), `async_register` in
  `async_setup` (needs `websocket_api` in the manifest's dependencies).
<!-- /agents -->
