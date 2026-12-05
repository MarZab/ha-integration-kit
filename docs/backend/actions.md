---
title: Actions
feature: actions
---

# Actions

Source: [_kit/services.py][] · tests: [tests/kit/test_services.py][], [tests/kit/test_actions.py][] ·
feature `actions`

Actions, once called services, let automations, scripts and other apps ask the integration to
do something or to answer something. You write one handler per action, with one decorator. The
kit adds the checks Home Assistant leaves to you, such as who may call it.

!!! when "When to use it"
    **Use it** for what someone outside the panel calls, such as `pantry.add_jar` from a phone
    shortcut.

    **Not for** what only the panel needs: that is a [WebSocket command](websocket.md).

## An action with a response

Pantry's `count` action tells how many jars are on a shelf. The decorator names the action, its
fields and its response:

```python
--8<-- "examples/pantry/custom_components/pantry/services.py:count"
```

Register every action in `async_setup`, not in `async_setup_entry`:

```python
--8<-- "examples/pantry/custom_components/pantry/services.py:register"
```

The action needs its description in `services.yaml`. It also needs its name in
`translations/en.json` and `strings.json`, with the same keys in both. A kit test fails until
they are there, so nothing ships undocumented.

Without a panel the starter has no `async_setup`. Add one, with
`CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)` next to it, as in Pantry's
`__init__.py`. Without `CONFIG_SCHEMA`, hassfest warns.

Then anyone can try it in Developer tools > Actions:

![Developer tools performing pantry.count, with the response below](../assets/action.png)

## Who may call it

| Argument | Who may call |
|---|---|
| `admin=True` | only admins: for actions that change files or settings |
| `access=Need(...)` | only someone with a [grant](grants.md) |

A call without a user, such as an automation's, still passes `admin=True`, as with Home
Assistant's own admin actions. With `access=` it needs a grant to `automations`.

## Its data

An action that reads the loaded entry gets it with `loaded_runtime_data`:

```python
store: PantryStore = loaded_runtime_data(call.hass, DOMAIN)
```

When the integration has no loaded entry, the caller gets Home Assistant's own translated error.
The log gets no `AttributeError`.

## Trying it

With `mise run dev:up` and `mise run dev:install`, call the action in Developer tools > Actions
of the dev Home Assistant.

<!-- agents -->
- `_kit/services.py`: `@service(name, schema, response=..., admin=..., access=...)` makes an
  action from an async handler, typed for `mypy --strict`.
- `async_register(hass, DOMAIN, *actions)` registers them, in `async_setup`.
- `admin=True` refuses a user who is not an admin. A call without a user still runs, as with
  Home Assistant's own admin actions.
- `access=Need(...)` refuses a caller without the grant. A call without a user needs a grant to
  `AUTOMATIONS`.
- `loaded_runtime_data(hass, DOMAIN)` returns the loaded entry's `runtime_data`. Without a
  loaded entry it raises Home Assistant's translated error.
- In every component, with or without the feature, every action is in `services.yaml` and has a
  name in `translations/en.json`:
  `tests/kit/test_actions.py` checks both, and that `services.yaml` lists no action that is not
  registered.
<!-- /agents -->
