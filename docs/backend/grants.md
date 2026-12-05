---
title: Grants
feature: grants
---

# Grants

Source: [_kit/access.py][], [frontend/src/kit/grant-editor.ts][] · tests: [tests/kit/test_access.py][]

Home Assistant cannot give one thing to chosen people. A user is an admin or not; there is no
way to say "Ana may read the family inbox, Bor may send from it, the kids see neither". The
`grants` feature adds a small grant table of the integration's own, and an editor for it.

!!! when "When to use it"
    **Use it** when the integration holds several things that belong to different people: inboxes,
    lists, shelves.

    **Not for** what the whole household shares, or what only admins use (`admin=True` on the
    commands is enough).

![The grant editor: who may do what with one shelf](../assets/grant-editor.png)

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

`defaults` are a new install's grants: they apply while none were ever stored, and again after
the integration was deleted. Removing every grant stores that, and they do not come back.

## Example

From Pantry, the integration behind these pictures:

```python
# async_setup
access = await async_setup_access(
    hass, DOMAIN, kinds=["shelf"], defaults=[Grant(ADMINS, EDIT, "shelf:*")]
)
await access.async_set("shelf:jams", [("person.dev", EDIT), ("person.user", CONTROL)])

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

The same panel, for the non-admin user: one shelf, no editor.

![Pantry as user/user](../assets/panel-user.png)

## The editor

Admins, and whoever has `edit` on a resource, change its grants in the panel:

```ts
import { GrantEditor } from "./kit/grant-editor.js";

html`${GrantEditor({
  hass: this.hass,
  domain: "pantry",
  resource: `shelf:${id}`,
  levels: { read: "See the jars", control: "Take jars", edit: "Manage the shelf" },
})}`;
```

`levels` names the levels the thing has, and the editor offers only those: Shoebox has two,
`{ read: "See", edit: "Change" }`, and no middle one. Without `levels` it offers all three with
the kit's names. A grant at a level it does not offer still shows, under the kit's name, so
nothing is hidden. The subjects are everyone logged in, admins, automations, each person and
each voice satellite.

Grants are kept in `.storage/<domain>.access`, every change is logged with who made it, a
renamed person keeps their grants, and refusals use `exceptions.not_allowed` from the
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
  `await async_setup_access(hass, DOMAIN, kinds=[...], defaults=[Grant(ADMINS, EDIT,
  "kind:*")])` in `async_setup` (defaults: a new install's grants);
  `access=Need(DOMAIN, level, lambda data: "kind:...")` on `@command`, `@subscription`,
  `@service` and `@tool`; `access_of(hass, DOMAIN)` for `can`, `require`, `visible` (lists),
  `async_set` (a new thing's first grants) and `async_remove_resource`.
- `access=` checks only the resource the request names: a handler that also reads or changes
  other resources checks each with `access_of(hass, DOMAIN).require(who, level, resource)`, or
  filters a list with `visible`.
- Refusals use `exceptions.not_allowed` in `translations/en.json`. The panel's
  `GrantEditor({ hass, domain, resource, levels })` (from `./kit/grant-editor.js`) changes grants;
  `levels` lists only the levels the thing has (two: `{ read: "See", edit: "Change" }`). Grants cannot protect
  entity states, events, files and backups, or an admin's automations: show only counts in
  entities, keep events short.
<!-- /agents -->
