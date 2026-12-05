---
title: Grants
feature: grants
---

# Grants

Source: [_kit/access.py][] · tests: [tests/kit/test_access.py][]

Home Assistant cannot give one thing to chosen people. A user is an admin or not; there is no
way to say "Ana may read the family inbox, Bor may send from it, the kids see neither". The
`grants` feature adds a small grant table of the integration's own, its checks, and the
commands a panel changes it with.

!!! when "When to use it"
    **Use it** when the integration holds several things that belong to different people: inboxes,
    lists, shelves.

    **Not for** what the whole household shares, or what only admins use (`admin=True` on the
    commands is enough).

## A grant

A grant is **who** + **level** + **resource**:

| Part | Values |
|---|---|
| who | `person.<x>` (that person's user), `everyone` (every logged-in user), `admins` (every user who is an admin at the time of asking, with a person or not), `automations` (calls without a user), `device:<id>` (a voice satellite, when Assist is asked on it without a user) |
| level | `read` < `control` < `edit`, Home Assistant's own three; the integration says what each means for its things, and a higher one includes the lower |
| resource | `kind:id`, a thing the integration names (`shelf:jams`), or `kind:*` for all of that kind |

Nothing granted is refused, **admins included**, and there are no deny rules. That is
deliberate: an admin who wants in can give themselves a grant, and it is logged. To let admins
in on purpose, grant `admins` (`ADMINS`), for example as a new thing's first grants: it follows
Home Assistant's admin flag at each request, so an admin without a person counts, and someone
who stops being an admin loses it at once.

The integration sets its first grants itself, once, in `async_setup_entry`: `access.stored` is
False until grants were stored (a new install, an update from a version without grants, adding
the integration again after deleting it). Not in `async_setup`: deleted and added again without
a restart, Home Assistant does not run `async_setup` again, and nobody would get access. Removing
every grant later stores that, and nothing puts them back.
`access.async_listen(listener)` calls `listener` after every change (unsubscribe with what it
returns), for what depends on the grants, such as who sees the panel: a grant changed, or who
it reaches (a user added, removed, made an admin or no longer one; a person linked to another
user).

## Example

From Pantry, the integration behind these pictures:

```python
# async_setup
await async_setup_access(hass, DOMAIN, kinds=["shelf"])

# async_setup_entry (runs again when the integration is deleted and added again)
access = access_of(hass, DOMAIN)
if not access.stored:  # a new install: admins manage every shelf
    await access.async_set("shelf:*", [(ADMINS, EDIT)])

# an action only someone who may read the shelf can call
SHELF_READ = Need(DOMAIN, READ, lambda data: f"shelf:{data['shelf']}")

@service("count", COUNT_SCHEMA, response=SupportsResponse.ONLY, access=SHELF_READ)
async def count(call): ...

# a list: only the shelves this user may read
visible = access_of(hass, DOMAIN).visible(who_of_connection(connection), READ, resources)
```

`access=` works the same on `@command`, `@subscription`, `@service` and `@tool`. It checks only
the resource the request names; a handler that touches other resources too checks each with
`access.require(who, level, resource)`.

The same panel, for the non-admin user: one shelf.

![Pantry as user/user](../assets/panel-user.png)

## Changing grants

The kit has no editor: who may do what is said differently by each integration (a shelf, an
inbox, a folder and the folders below it), so each draws its own, with these commands. Both
answer only admins and whoever has `edit` on the resource:

| Command | Data | Answer |
|---|---|---|
| `<domain>/access/grants` | `resource` | `{grants: [{who, level}]}` |
| `<domain>/access/set` | `resource`, `grants: [{who, level}]` | replaces the resource's grants |

`who` is `person.<x>`, `everyone`, `admins`, `automations` or `device:<id>`; the people to offer
are Home Assistant's `person` entities (`hass.states`).

Grants are kept in `.storage/<domain>.access`, every change is logged with who made it, a
renamed person keeps their grants, a removed person's grants are removed with it (Home Assistant
gives its entity id to the next person of the same name, who must not inherit them; logged too),
and refusals use `exceptions.not_allowed` from the
integration's `translations/en.json`.

## What grants cannot protect

Entity states (every user sees them: show counts, not content), events (admins can subscribe to
all of them: keep them short), files and backups, and an admin's automations (they call actions
without a user).

If Home Assistant ever gets per-user permissions of its own, every check already goes through
one function (`can()`), so the kit can ask Home Assistant first and keep its own table only for
what Home Assistant cannot express.

<!-- agents -->
- `_kit/access.py` (`grants` feature): who may do what with the integration's own things. A
  grant is who (`person.<x>`, `EVERYONE`, `ADMINS` (admins at the time of asking),
  `AUTOMATIONS` for calls without a user,
  `device:<id>` for a voice satellite), a level (`READ` < `CONTROL` < `EDIT`) and a resource
  (`kind:id` or `kind:*`); nothing granted is refused, admins included.
  `await async_setup_access(hass, DOMAIN, kinds=[...])` in `async_setup`; the first grants
  in `async_setup_entry` (not `async_setup`: it does not run again when the integration is
  deleted and added again), when `access.stored` is False (a new install); a removed person's
  grants are removed with it;
  `access=Need(DOMAIN, level, lambda data: "kind:...")` on `@command`, `@subscription`,
  `@service` and `@tool`; `access_of(hass, DOMAIN)` for `can`, `require`, `visible` (lists),
  `async_set` (a new thing's first grants) and `async_remove_resource`.
- `access=` checks only the resource the request names: a handler that also reads or changes
  other resources checks each with `access_of(hass, DOMAIN).require(who, level, resource)`, or
  filters a list with `visible`.
- Refusals use `exceptions.not_allowed` in `translations/en.json`. The kit has no grant editor:
  the panel draws its own with `<domain>/access/grants` and `<domain>/access/set` (admins and
  `edit` on the resource only). Grants cannot protect
  entity states, events, files and backups, or an admin's automations: show only counts in
  entities, keep events short.
<!-- /agents -->
