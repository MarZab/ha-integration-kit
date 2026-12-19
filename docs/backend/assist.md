---
title: Assist tools
---

# Assist tools

Source: [_kit/llm.py][] · feature `assist`

Let a conversation agent ask the integration directly. "How much plum jam is left?" is answered
from the integration's own data, not from an entity. You write each tool as one decorated function.

!!! when "When to use it"
    **Use it** when people will ask a voice assistant about the integration's own data, which no
    entity shows.

    **Not for** what an entity already shows: Assist reads exposed entities itself.

## A tool

A tool goes in the integration's `llm.py`. This tool tells what is on a shelf:

```python
--8<-- "examples/pantry/custom_components/pantry/llm.py:imports"
--8<-- "examples/pantry/custom_components/pantry/llm.py:tool"
```

| Argument | What it is for |
|---|---|
| `DOMAIN`, `"jars"` | the tool's name, `pantry__jars` |
| the description | tells the model when to use the tool |
| the parameters | what the model may pass, as a schema |
| `writes=True` | a tool that changes something; without it the tool is read-only |
| `access=Need(...)` | answers only someone with a [grant](grants.md) |

## Offering the tools

`async_get_tools` in the same `llm.py` offers the tools to an assistant:

```python
--8<-- "examples/pantry/custom_components/pantry/llm.py:offer"
```

`LLMTools` also takes a short `prompt`, for what the model should know about all the tools.

`exposed()` is true only for an assistant the user exposed one of the integration's entities to.
The user does that in Settings > Voice assistants > Expose. Data the user kept from an assistant
stays out of it:

![Settings > Voice assistants > Expose: the integration's sensors exposed to Assist](../assets/assist-expose.png)

## Trying it

A test calls the tool as an assistant would. The answer is a `ToolResult`: what the tool
returned is in `.data`, and `.error` is true when it raised.

```python
from homeassistant.core import Context
from homeassistant.helpers.llm import LLMContext, ToolInput

context = LLMContext(platform="test", context=Context(), language="en",
                     assistant="conversation", device_id=None)
result = await jars.async_call(hass, ToolInput("pantry__jars", {"shelf": "jams"}), context)
assert result.data == {"shelf": "Jams", "jars": {"Apricot": 4, "Plum": 2, "Fig": 1}}
```

<!-- agents assist -->
- `_kit/llm.py`: `@tool(DOMAIN, name, description, parameters)` makes an Assist tool in the
  integration's own `llm.py`, which Home Assistant loads without a manifest dependency.
- Offer the tools only when `exposed(hass, DOMAIN, llm_context)` is true: the user exposed one of
  the integration's entities to that assistant.
- A tool is read-only unless `writes=True`. `title=` sets its shown title (default: `name` with
  spaces, capitalized).
- `access=Need(...)` answers the asking user, or without one the voice satellite (`device:<id>`).
  A call with neither is refused: `AUTOMATIONS` does not reach a tool.
- Raise `HomeAssistantError` for a failure: the tool answers it as its error.
<!-- /agents -->
