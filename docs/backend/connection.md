---
feature: connection
title: Connection
---

# Connection

Source: [_kit/connection.py][] · tests: [tests/kit/test_connection.py][] · feature `connection`

An integration that talks to a device or service asks for the connection when it is added: an
address and a token. The kit's `ConnectionFlow` checks it before the entry is added, asks for a
new token when the old one stops working (reauth), and lets the user change the connection
without adding the integration again (reconfigure).

!!! when "When to use it"
    **Use it** when the integration logs in to something: a cloud account, a device with a key.

    **Not for** settings the user changes later, such as how often to poll: those are
    [options](options.md).

## The config flow

The flow lists the connection's fields and says how to check them:

```python
CONNECTION = probatio.Schema(
    {
        probatio.Required(CONF_HOST): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
        probatio.Required(CONF_API_TOKEN): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)


class ExampleConfigFlow(ConnectionFlow, domain=DOMAIN):
    VERSION = 1
    CONNECTION = CONNECTION

    async def async_connect(self, data: dict[str, Any]) -> Connected:
        api = Api(async_get_clientsession(self.hass), data[CONF_HOST], data[CONF_API_TOKEN])
        account = await api.async_account()
        return Connected(unique_id=account.id, title=account.name)
```

`async_connect` raises `InvalidAuth` when the token is refused and `CannotConnect` when nothing
answers. A service without an account id can still tell a token of another account: it cannot see
what the entry uses (a device, a meter). `async_connect` then raises `WrongAccount`. A new component with the `connection` feature has this flow, an `api.py` with the
client to replace, and its tests.

| Step | What the user sees | What happens |
|---|---|---|
| `user` | every field of `CONNECTION` | checked; the entry's unique id is the account's, so the same account is added once |
| `reauth_confirm` | only the secret fields (password selectors and keys such as `api_token`) | checked with the saved address; a token of another account aborts with `wrong_account` |
| `reconfigure` | every field, filled in except the secrets | checked; a secret left empty keeps the saved one; another account aborts |

After reauth or reconfigure the entry is saved and reloaded. When `async_connect` returns
`unique_id=None` (the service has no account id), the account is not checked.

| Error | The form shows |
|---|---|
| `InvalidAuth` | `invalid_auth` |
| `CannotConnect` | `cannot_connect` |
| `WrongAccount` | `wrong_account` |
| anything else | `unknown`, and the log has the traceback |

## Asking for more

Adding an integration often needs more than the connection: which device, what to sync. The user
step checks the connection and the account first, then calls `async_connected`, which adds the
entry. Override it to go on with steps of the integration's own:

```python
async def async_connected(self, data: dict[str, Any], connected: Connected) -> ConfigFlowResult:
    self.connection = data
    return await self.async_step_device()

async def async_step_device(self, user_input=None) -> ConfigFlowResult:
    if user_input is not None:
        return self.async_create_entry(title=..., data={**self.connection, **user_input})
    return self.async_show_form(step_id="device", data_schema=...)
```

A unique id known only later (a device's) is set in that step, with
`await self.async_set_unique_id(...)` and `self._abort_if_unique_id_configured()`.

## When the token stops working

Raise `ConfigEntryAuthFailed` where the integration finds out: in `async_setup_entry`, or in a
[coordinator](polling.md). Home Assistant then shows "Reconfigure needed" on the integration and
starts the reauth step. Nothing else is needed.

```python
except InvalidAuth as err:
    raise ConfigEntryAuthFailed(str(err)) from err
```

## Texts

| Key in `translations/en.json` | For |
|---|---|
| `config.step.user`, `reauth_confirm`, `reconfigure` | the three forms; in `reauth_confirm` and `reconfigure`, `{title}` is the entry's title |
| `config.error.invalid_auth`, `cannot_connect`, `unknown`, and `wrong_account` with `WrongAccount` | the errors |
| `config.abort.already_configured`, `reauth_successful`, `reconfigure_successful`, `wrong_account` | how each flow ends |

## Trying it

A new component's `tests/conftest.py` answers the client's requests (`aioclient_mock`), so every
test runs without a network. Its `tests/test_config_flow.py` adds an account, shows the errors,
renews a token, refuses another account's token and changes the address. Reauth and reconfigure
start from the entry:

```python
result = await entry.start_reauth_flow(hass)
result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_TOKEN: "new"})
assert result["reason"] == "reauth_successful"
```

<!-- agents -->
- `_kit/connection.py` (`connection` feature): `ConnectionFlow` is the config flow; a subclass sets
  `CONNECTION` (the user step's schema) and `async_connect(data) -> Connected`.
- `async_connect` raises `CannotConnect`, `InvalidAuth` or `WrongAccount`; raise `WrongAccount`
  only for a service without an account id to compare.
- Reauth and reconfigure abort with `wrong_account` when `Connected.unique_id` differs from the
  entry's; a `unique_id` of `None` skips that check and the one-entry-per-account check.
- Override `async_connected(data, connected)` to go on with steps of the integration's own; by
  default it adds the entry.
- `ConfigEntryAuthFailed` raised in setup or by a coordinator starts reauth.
- The entry type `<Name>ConfigEntry` lives in `coordinator.py` (without the feature: in
  `database.py` with a database, else `const.py`),
  not `__init__.py`, so every module imports it without a cycle.
- A new component has `api.py`, a coordinator, a sensor and their tests; `tests/conftest.py`
  answers the client with `aioclient_mock`.
- Its one option, `refresh_minutes` in the `advanced` section, is read by `coordinator.py` from
  `entry.options`.
<!-- /agents -->
