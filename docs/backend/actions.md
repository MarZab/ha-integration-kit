---
title: Actions
---

# Actions

Source: [_kit/services.py][] · tests: [tests/kit/test_services.py][], [tests/kit/test_actions.py][]

Actions (once called services) are how automations, scripts, the Developer tools and other
apps ask the integration to do something, or to answer something. `_kit/services.py` registers
them from a decorator, typed, with the checks Home Assistant leaves to you: admin-only actions,
[grants](grants.md), and a clear error when the integration is not loaded.

!!! when "When to use it"
    **Use it** for what someone outside the panel calls: an automation, a script, a phone app
    over the REST API (`pantry.add_jar` from a phone shortcut).

    **Not for** what only the panel needs: that is a [WebSocket command](websocket.md).

## An action with a response

For example, an action that tells how many jars are on a shelf:

```python
@service(
    "count",
    {probatio.Required("shelf"): probatio.In(list(SHELVES))},
    response=SupportsResponse.ONLY,
)
async def count(call: ServiceCall) -> ServiceResponse:
    store: PantryStore = loaded_runtime_data(call.hass, DOMAIN)
    jars = await store.async_jars(call.data["shelf"])
    return {"jars": jars, "total": sum(jars.values())}


async_register(hass, DOMAIN, count)        # in async_setup, not in async_setup_entry
```

Then it is there for anyone to try, in Developer tools > Actions:

![Developer tools performing pantry.count, with the response below](../assets/action.png)

The action also needs its description in `services.yaml` and its name and fields in
`translations/en.json`; a kit test fails until both are there, so nothing ships undocumented.

## Who may call it

- `admin=True`: only admins. A call without a user (an automation an admin wrote) still
  works, as with Home Assistant's own admin actions. For actions that change files or settings.
- `access=Need(...)`: only someone with a [grant](grants.md). An automation's call has no user,
  so it needs a grant to `automations`.

`loaded_runtime_data` raises Home Assistant's own translated error when the integration has no
loaded entry, instead of an `AttributeError` in the log.

<!-- agents -->
- `_kit/services.py`: `@service(name, schema, response=..., admin=..., access=...)`,
  `async_register` (in `async_setup`), `loaded_runtime_data` (Home Assistant's translated error
  when the entry is not loaded). Every action is in `services.yaml` and `translations/en.json`.
<!-- /agents -->
