---
title: Assist tools
---

# Assist tools

Source: [_kit/llm.py][] · feature `assist`

Lets a conversation agent (OpenAI, Anthropic, Ollama, ...) ask the integration directly: "how
much plum jam is left?" is answered from the pantry's database, not from an entity. `@tool` names
the tool after the domain, marks it read-only unless `writes=True`, and takes `access=` for
[grants](grants.md); `exposed()` offers the tools only to an assistant the user exposed one of
the integration's entities to.

!!! when "When to use it"
    **Use it** when people will ask a voice assistant about the integration's own data, which no
    entity shows.

    **Not for** what an entity already shows: Assist reads exposed entities itself.

```python
@tool(DOMAIN, "jars", "The jars on the shelves, by kind.", {probatio.Optional("kind"): str})
async def jars(hass, args, llm_context):
    store = get_store(hass)
    return {"jars": [jar.as_dict() for jar in store.jars(kind=args.get("kind"))]}
```

<!-- agents assist -->
- `_kit/llm.py`: Assist tools in the integration's `llm.py`: `@tool(DOMAIN, name, description,
  parameters)` (read-only unless `writes=True`; `access=` for grants), `exposed(hass, DOMAIN,
  llm_context)` to offer them only to an assistant the user exposed one of the integration's
  entities to.
<!-- /agents -->
