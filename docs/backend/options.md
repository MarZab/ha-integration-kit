---
title: Options
---

# Options

Source: [_kit/options.py][] · tests: [tests/kit/test_options.py][]

Options are the settings a user changes after adding the integration: Settings > Devices &
services > the integration > Configure. The kit's `OptionsFlowMenu` is Home Assistant's
`OptionsFlowWithReload` with the steps written as schemas: one step is a form, more are a menu.
The entry reloads when the options change. Every integration has it, and a new component starts with a
one-step options flow.

!!! when "When to use it"
    **Use it** for what the user may change later: how often to poll, which devices to show,
    thresholds.

    **Not for** what the config flow asks to connect (a host, a token): that is
    `async_step_reconfigure`, and an expired token is `async_step_reauth`. Not for
    the integration's own state: use a [store](store.md).

## Steps

A class lists its steps in `STEPS`, each a schema written as Home Assistant's own flows write
them (`probatio`, selectors and `section`). Here, an integration that has a sensor for each
shelf of jars asks in two steps which shelves get a sensor, and below how many jars a shelf is
low:

```python
--8<-- "examples/pantry/custom_components/pantry/config_flow.py:options"
```

The config flow gives Home Assistant this class for its Configure button:

```python
@staticmethod
@callback
def async_get_options_flow(config_entry: ConfigEntry) -> PantryOptionsFlow:
    return PantryOptionsFlow()
```

| `STEPS` | What Configure shows |
|---|---|
| one step | its form; sending it saves the options |
| several steps | a menu of the steps and Save; each step goes back to the menu, Save stores all of them |

Closing the dialog before Save keeps nothing. Each form shows the saved values, and a field the
user clears is removed from the options. `init` and `save` are the menu's own steps and cannot be
in `STEPS`.

| To change | Do this |
|---|---|
| refuse values | override `async_validate(step_id, user_input)`: it returns `{field or "base": error}`, and the form shows again with the error |
| a form that depends on the integration's state | override `schema(step_id)` to return it |
| a step that is not one form (a preview, a list to pick from) | write its `async_step_<name>` method and list the name in `STEPS` (any value) for the menu; the method keeps its changes in `self.options` and ends with `return await self.async_step_init()` |

## Reading the options

The integration reads the options from `entry.options`, as the user sent them; a section's
fields are under the section's key. They are empty until the user saves once, so each is read
with its default. Here, the low limit in the `low` section:

```python
low = entry.options.get(CONF_LOW, {}).get(CONF_LOW_JARS, DEFAULT_LOW_JARS)
```

The entry reloads when the options change (`OptionsFlowWithReload`), so the integration has no
update listener for them. With one, Home Assistant refuses to save the options: the user's Save
fails with an error.

## Texts

Every text is in `translations/en.json` under `options`. For the steps above, without the
field descriptions:

```json
"options": {
  "step": {
    "init": {
      "title": "Shelf options",
      "menu_options": {"shelves": "Shelves", "alerts": "Alerts", "save": "Save"}
    },
    "shelves": {
      "title": "Shelves",
      "data": {"shelves": "Shelves with a sensor", "show_empty": "Empty shelves too"}
    },
    "alerts": {
      "title": "Alerts",
      "sections": {"low": {"name": "Running low", "data": {"low_jars": "Low below"}}}
    }
  },
  "error": {"no_shelves": "Choose at least one shelf."}
},
"selector": {"shelf": {"options": {"jams": "Jams", "spices": "Spices", "pickles": "Pickles"}}}
```

| Text | Where |
|---|---|
| the menu's title and entries, Save included | `step.init` |
| a step's title and fields | `step.<step>`: `data`, and `data_description` for the help under a field |
| a section's title and fields | `step.<step>.sections.<section>` |
| an error from `async_validate` | `error` |
| the options of a select selector with a `translation_key` | `selector.<key>.options` (outside `options`) |

## Trying it

Every test that shows a flow step checks its texts: each field, section, menu option, error,
abort reason and translated selector option of the component's config, options and subentry
flows needs its text in `translations/en.json`, or the test fails and names what to add. Home
Assistant checks its own integrations the same way; without it a user sees the bare key.

A new component's `tests/test_config_flow.py` sends its options and checks they are saved and the
entry reloads:

```python
result = await hass.config_entries.options.async_init(setup_entry.entry_id)
result = await hass.config_entries.options.async_configure(result["flow_id"], options)
assert setup_entry.options == options
```

Here `options` is the values the test sends, such as `{CONF_VERBOSE: True}`. A menu goes step
by step: `async_configure(flow_id, {"next_step_id": "shelves"})` opens a step, sending its form
goes back to the menu, and `{"next_step_id": "save"}` saves.

<!-- agents -->
- `_kit/options.py`: `OptionsFlowMenu` is `OptionsFlowWithReload` with `STEPS = {step id: schema}`;
  `async_get_options_flow` returns it.
- In a subclass write `STEPS: ClassVar[Mapping[str, Any]] = {...}`: without the annotation ruff
  refuses it (RUF012).
- Schemas are `probatio.Schema` (`import probatio`), as Home Assistant 2026.12 types its flows: a
  `voluptuous.Schema` fails mypy in `add_suggested_values_to_schema`.
- Several steps make a menu ending in Save, which stores all changes at once; closing the dialog
  keeps nothing. `init` and `save` are not step ids (`TypeError`).
- The entry reloads when the options change: add no update listener, or Home Assistant refuses to
  save the options.
- `entry.options` is empty until the user saves once: read each option with its default.
- Override `schema(step_id)` for a form built from state, `async_validate` for errors from
  `options.error`.
- A step that is not one form: its own `async_step_<name>`, its name in `STEPS`, and
  `return await self.async_step_init()` at its end.
- Connection settings (host, token) are `async_step_reconfigure` and `async_step_reauth`, not
  options.
- Every flow step a test shows needs its texts in `translations/en.json`; the test names what is
  missing.
<!-- /agents -->
