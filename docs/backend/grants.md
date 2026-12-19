---
title: Grants
feature: grants
---

# Grants

Source: [_kit/access.py][] · tests: [tests/kit/test_access.py][]

Give each of the integration's things to chosen people. Home Assistant only knows admins and
everyone else, so it cannot let Ana read the family inbox while the kids see nothing. The kit
adds a grant table of the integration's own and checks it on every request.

![A grant editor: who may view, use or edit each shelf](../assets/grants.png)

!!! when "When to use it"
    **Use it** when the integration holds things that belong to different people.

    **Not for** what the whole household shares. For what only admins use, `admin=True` on the
    commands is enough.

## An example

Here each user sees only the shelves they have a grant for:

```python
# async_setup
await async_setup_access(hass, DOMAIN, kinds=["shelf"])

# async_setup_entry (runs again when the integration is deleted and added again)
--8<-- "examples/pantry/custom_components/pantry/__init__.py:first-grants"

# an action only someone who may read the shelf can call
SHELF_READ = Need(DOMAIN, READ, lambda data: f"shelf:{data['shelf']}")

@service("count", COUNT_SCHEMA, response=SupportsResponse.ONLY, access=SHELF_READ)
async def count(call): ...

# a list: only the shelves this user may read
visible = access_of(hass, DOMAIN).visible(who_of_connection(connection), READ, resources)
```

## A grant

A grant gives **who** a **level** on a **resource**. Who can be:

| Who | Means |
|---|---|
| `person.<x>` | that person's user |
| `everyone` | every logged-in user |
| `admins` | every user who is an admin at the time of asking, with a person or not |
| `automations` | calls without a user |
| `device:<id>` | a voice satellite, when Assist is asked on it without a user |

The levels are Home Assistant's own three. The integration says what each means for its
things. A higher level includes the lower ones:

| Level | Includes |
|---|---|
| `read` | |
| `control` | `read` |
| `edit` | `control` and `read` |

The resource is a thing the integration names:

| Resource | Means |
|---|---|
| `shelf:jams` | one thing, as `kind:id` |
| `shelf:*` | every thing of that kind |

Without a grant the answer is no, **for admins too**. There are no deny rules: a grant only
allows. An admin who wants in can give themselves a grant, and that is logged.

To let admins in on purpose, grant `admins` (`ADMINS`), for example as a new thing's first
grants. It follows Home Assistant's admin flag at each request. An admin without a person
counts, and someone who stops being an admin loses it at once.

## Checking a request

`access=Need(...)` on a decorator refuses anyone without a grant before the handler runs. It
works the same on each of them:

| Decorator | Guards |
|---|---|
| `@command`, `@subscription` | a [WebSocket command](websocket.md) |
| `@service` | an [action](actions.md) |
| `@tool` | an [Assist](assist.md) tool |
| `@handler` | an [HTTP view](http.md) |

`access=` checks only the resource the request names. When the resource is only known after a
lookup, such as the room of a plant, the handler checks it with `require()`. It raises the
refusal the asker sees:

```python
plant = await store.async_plant(msg["plant"])
access_of(hass, DOMAIN).require(who_of_connection(connection), CONTROL, f"room:{plant['room']}")
```

For a list, `access.visible()` keeps only what the asker may see.

## The first grants

Set the first grants in `async_setup_entry` while `access.stored` is False, as the example does.
It is False until grants were first stored, so they are set once. `async_setup` does not run
again when the integration is deleted and added back.

## Following changes

`access.async_listen(listener)` calls `listener` after every change, for what depends on the
grants, such as who sees the panel. Unsubscribe with what it returns. It also calls `listener`
when who a grant reaches changes, such as a user made an admin.

## Changing grants

The kit has no editor. Each integration says who may do what in its own way, so each draws its
own editor with these commands:

| Command | Data | Answer |
|---|---|---|
| `<domain>/access/grants` | `resource` | `{grants: [{who, level}]}` |
| `<domain>/access/set` | `resource`, `grants: [{who, level}]` | replaces the resource's grants |

A panel can draw one as a table, a row for each person and a column for each shelf: the
picture at the top of this page.

Both answer only admins and whoever has `edit` on the resource. `who` takes the values in
[A grant](#a-grant). The people to offer are Home Assistant's `person` entities, from
`hass.states`.

## What grants cannot protect

| Not protected | Why | What to do |
|---|---|---|
| entity states | every user sees them | show counts, not content |
| events | admins can subscribe to all of them | keep them short |
| files and backups | grants do not reach them | |
| an admin's automations | they call actions without a user | |

## Trying it

The dev Home Assistant has a second user, user/user, who is not an admin.
`mise run dev:panel -- --user user` opens the panel as that user.

In a test, a grant reaches a user through a person whose `user_id` is that user.
`hass_read_only_user` is a user who is not an admin:

```python
hass.states.async_set("person.ana", "home", {"user_id": hass_read_only_user.id})
await access_of(hass, DOMAIN).async_set("room:kitchen", [("person.ana", CONTROL)])
client = await hass_ws_client(hass, hass_read_only_access_token)
```

The kit's own tests are in [tests/kit/test_access.py][].

<!-- agents -->
- `_kit/access.py` (`grants` feature): a grant gives who (`person.<x>`, `EVERYONE`, `ADMINS`,
  `AUTOMATIONS`, `device:<id>`) a level (`READ` < `CONTROL` < `EDIT`) on `kind:id` or `kind:*`.
- Without a grant the answer is no, for admins too (grant `ADMINS`). There are no deny rules.
- `await async_setup_access(hass, DOMAIN, kinds=[...])` runs once in `async_setup`; a kind is
  lower-case letters and `_`.
- A grant names a person, never a user id: for what the asker creates, grant the `person.*`
  values of `access.subjects(who)`.
- In a test a non-admin is `hass_read_only_user` with `hass_ws_client(hass,
  hass_read_only_access_token)`, and sees nothing until a state links them:
  `hass.states.async_set("person.x", "home", {"user_id": user.id})`.
- Set the first grants in `async_setup_entry` when `access.stored` is False, not in `async_setup`,
  which does not run again when the integration is deleted and added again.
- Removing every grant is stored too: nothing puts the first grants back.
- `access=Need(DOMAIN, level, lambda data: "kind:...")` works on `@command`, `@subscription`,
  `@service`, `@tool` and `@handler`, and checks only the resource the request names.
- A handler that reads or changes other resources checks each with
  `access_of(hass, DOMAIN).require(who, level, resource)`, or filters a list with `visible`.
- Who asks: `who_of_connection` (WebSocket), `who_of_request` (HTTP view), `async_who_of_context`
  (action) and `async_who_of_llm` (Assist tool).
- `who_of_request` is `NOBODY` for a device token or a system user; `async_who_of_context` treats
  a call without a user, or by a system user, as an automation (`AUTOMATIONS`).
- Call `async_remove_resource` when a thing is removed. A removed person's grants go by themselves;
  a removed device's grants stay, giving nobody anything.
- `async_listen` fires after every change of the grants and of who they reach (users added,
  removed, made admin or not, a person linked to another user): re-check there.
- A refusal is `NotAllowed`, a `ServiceValidationError` with `exceptions.not_allowed`; a bad grant
  sent to `<domain>/access/set` uses `exceptions.invalid_grant`. Both go in `translations/en.json`.
- The kit has no grant editor: the panel builds one on `<domain>/access/grants` and
  `<domain>/access/set`, which answer admins and `EDIT` on the resource only.
- Grants cannot protect entity states, events, files and backups, or an admin's automations:
  entities show only counts, events stay short.
<!-- /agents -->
