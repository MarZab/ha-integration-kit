---
title: Grants
feature: grants
---

# Grants

Source: [_kit/access.py][] · tests: [tests/kit/test_access.py][]

Give each of the integration's things to chosen people. Home Assistant only knows admins and
everyone else, so it cannot let Ana read the family inbox while the kids see nothing. The kit
adds a grant table of the integration's own and checks it on every request.

![Pantry's grant editor: who may view, use or edit each shelf](../assets/grants.png)

!!! when "When to use it"
    **Use it** when the integration holds things that belong to different people, such as the
    shelves of a pantry.

    **Not for** what the whole household shares. For what only admins use, `admin=True` on the
    commands is enough.

## An example

Pantry lets each user see only the shelves they have a grant for:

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

Nothing granted is refused, **admins included**. There are no deny rules. An admin who wants in
can give themselves a grant, and that is logged.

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

Pantry's panel draws one as a table, a row for each person and a column for each shelf: the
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
- `_kit/access.py` is the `grants` feature: who may do what with the integration's own things.
- A grant is who, a level and a resource.
- Who is `person.<x>`, `EVERYONE`, `ADMINS`, `AUTOMATIONS` or `device:<id>`.
- `ADMINS` reaches every user who is an admin at the time of asking.
- `AUTOMATIONS` reaches calls without a user.
- `device:<id>` reaches a voice satellite, when Assist is asked on it without a user.
- The levels are `READ` < `CONTROL` < `EDIT`. A higher one includes the lower.
- A resource is `kind:id` or `kind:*`. Its kind is one of the `kinds` given to
  `async_setup_access`.
- Nothing granted is refused, admins included. There are no deny rules.
- `await async_setup_access(hass, DOMAIN, kinds=[...])` runs in `async_setup`. It loads the
  grants and registers the editor's commands.
- The first grants are set in `async_setup_entry` when `access.stored` is False: a new install,
  an update from a version without grants, or the integration deleted and added again. Removing
  every grant is stored too, and nothing puts them back.
  `async_setup` does not run again when the integration is deleted and added again.
- `access=Need(DOMAIN, level, lambda data: "kind:...")` works on `@command`, `@subscription`,
  `@service`, `@tool` and `@handler`.
- `access_of(hass, DOMAIN)` gives `can`, `require`, `visible` (lists), `async_set` (a new
  thing's first grants), `async_remove_resource` (a removed thing's grants) and `async_listen`.
- `access=` checks only the resource the request names. A handler that also reads or changes
  other resources checks each with `access_of(hass, DOMAIN).require(who, level, resource)`, or
  filters a list with `visible`.
- `async_listen` also fires when who the grants reach changes: a user added, removed, made an
  admin or no longer one, or a person linked to another user.
- Grants are kept in `.storage/<domain>.access`.
- Every change of the grants is logged with who made it.
- A renamed person keeps their grants.
- A removed person's grants are removed with it: Home Assistant gives its entity id to the next
  person of the same name. The removal is logged.
- Refusals use `exceptions.not_allowed` in `translations/en.json`. A bad grant sent to
  `<domain>/access/set` uses `exceptions.invalid_grant`.
- The kit has no grant editor. The panel draws its own with `<domain>/access/grants` and
  `<domain>/access/set`, which answer admins and `edit` on the resource only.
- Grants cannot protect entity states, events, files and backups, or an admin's automations.
  Entities show only counts. Events stay short.
- Every check goes through `Access.can()`. If Home Assistant gets per-user permissions of its
  own, the kit can ask Home Assistant there first and keep its table only for what Home
  Assistant cannot express.
<!-- /agents -->
