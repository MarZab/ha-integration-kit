---
title: A database
feature: database
---

# A database

Source: [_kit/sqlite.py][], [_kit/rows.py][], [_kit/database.py][], [_kit/backup.py][] · tests:
[tests/kit/test_sqlite.py][], [tests/kit/test_rows.py][], [tests/kit/test_database.py][]

Keep the integration's own data, such as years of readings, in a SQLite file of its own. The
file survives everything a Home Assistant install goes through, from a schema upgrade to a full
disk. You declare the tables and write the queries.

!!! when "When to use it"
    **Use it** when the integration's data is its own and grows, such as rows you query by date.

    **Not for** small settings read whole: keep those in a [versioned Store](store.md).
    Data polled from a device does not need it either.

## Tables

Declare the tables once in Python with `_kit/rows.py`. The schema, the upgrades and the
conversion of every row come from them:

```python
ITEMS = Table(
    "items",
    (
        text("id", "TEXT PRIMARY KEY"),
        text("name", "TEXT NOT NULL"),
        time("due_at"),                     # a datetime, stored as microseconds (UTC)
        day("day"),                         # a date, stored as ISO text
        flag("done"),                       # a bool, stored as 0/1
        json("tags", dump=list).added(2),   # added by schema version 2
    ),
    indexes={"items_due": "due_at"},
)
SCHEMA_VERSION = 2
conn = open_database(path, SCHEMA_VERSION, schema(ITEMS), upgrades(ITEMS))
```

A column has four parts:

| Part | In the example |
|---|---|
| its name | `"name"` |
| its SQL as it goes into `CREATE TABLE` | `"TEXT NOT NULL"` |
| how a value is stored and loaded | `text`, or a `Column` of your own |
| the schema version that added it | `.added(2)`; a table has `since` |

| Column | Stores |
|---|---|
| `text`, `integer`, `real` | text and numbers |
| `time` | a datetime, as microseconds (UTC) |
| `day` | a date, as ISO text |
| `flag` | a bool, as 0 or 1 |
| `json` | a JSON value, as its text |

## Upgrades

When you change a table, raise `SCHEMA_VERSION`. The upgrades for older files come from the
versions on the columns:

| Change | Upgrade |
|---|---|
| a column added later | `ALTER TABLE ... ADD COLUMN` for older files |
| a table added later | created whole |
| a column changed, such as to another type | needs SQL of its own |

A `NOT NULL` column added later needs a `DEFAULT`. `flag` has one, 0.

A user may install an older version again, and it must never misread what a newer one wrote:
it refuses a database with a newer schema version. The same goes for the integration's
[other saved data](../release.md#saved-data-and-older-versions).

## Rows

```python
conn.execute(ITEMS.upsert("id"), ITEMS.row(item))      # a dict, or a dataclass's fields
ITEMS.select(conn, eq(done=False) & Q("due_at < ?", now), "due_at", limit=10)   # dicts
ITEMS.count(conn, eq(done=True))
ITEMS.update(conn, {"done": True, "due_at": None}, eq(id=item_id))   # rows changed
conn.execute("DELETE FROM items WHERE id = ?", (item_id,))   # deleting is plain SQL
```

| Call | What it does |
|---|---|
| `row(item)` | a dict or a dataclass as the table's row |
| `insert()`, `insert("INSERT OR REPLACE")` | writes a whole row |
| `upsert(key, keep=[...])` | writes a whole row, or updates the row with the same key but the `keep` columns |
| `without("ics")` | the table for statements that leave some columns alone |
| `update(conn, values, where)` | sets some columns of the rows `where` matches |
| `select()` | the rows, as dicts |
| `count()` | the number of rows |

A whole-row write writes a missing value as NULL. A column's `DEFAULT` only fills older rows.

## Where

| Piece | Matches |
|---|---|
| `Q("due_at < ?", now)` | a piece of SQL with its values |
| `eq(owner=x, deleted_at=None)` | each column equal to its value |
| `one_of("kind", kinds)` | the column is one of the values |

Pieces combine with `&` and `|`. Their values are converted by type, not by column: a
`datetime` to microseconds, a `date` to ISO text, a `bool` to 0/1. Anything else goes in as it
is, so compare a `json` column with the text it stores.
Values always go in as parameters, never into the SQL text.

A query the helpers do not cover, such as one with `GROUP BY`, stays SQL. Use `cols` for the
column list and `load()` for the rows.

## Plain SQL

Without tables in Python, `open_database(path, version, schema, upgrades)` takes the SQL itself:

```python
SCHEMA_VERSION = 3
SCHEMA = "CREATE TABLE IF NOT EXISTS entries (...); CREATE INDEX IF NOT EXISTS ...;"
UPGRADES = {2: "ALTER TABLE entries ADD COLUMN amount_ml INTEGER;", 3: "..."}  # from v-1 to v

conn = open_database(path, SCHEMA_VERSION, SCHEMA, UPGRADES)   # in the executor
```

`SCHEMA` runs on every open. A new table or index needs no new version. A changed column does.

## What happens to the file

`open_database` opens the file at the schema version the code knows:

| The file is | What happens |
|---|---|
| new | it gets the schema |
| older | it is **copied next to itself first**, then upgraded in one transaction |
| newer, after someone went back to an older release | it is **refused untouched**, with an error that says which version wrote it |

When an upgrade fails, nothing changed, and the copy is there anyway. An older version never
misreads newer data.

`database_info(path)` gives diagnostics and system health the file, its size and its version.

## Where the file is

An integration's own files go into `.storage/<domain>/`, where Home Assistant's own integrations
keep theirs. `data_folder(hass, DOMAIN)` in `_kit/remove.py` gives the folder:

| What | Where | In backups |
|---|---|---|
| a database, photos and other records | `.storage/<domain>/` | yes |
| a [Store](store.md) | `.storage/<domain>.<name>` | yes |
| what can be made again, such as thumbnails | `.cache/<domain>/` | no |

Never name a Store just `<domain>`: its file would be where the folder goes.

The folder is hidden, so say in your README where the file is. If people want the files
themselves, such as their photos, give them a download.

### Moving a file from somewhere else

An integration that kept its files elsewhere can move them on the first start of a new release:

- Raise `VERSION` in the config flow, and add an `async_migrate_entry` that returns True for the old
  version and leaves the entry's version as it is. Without it Home Assistant does not set the entry up.
- Move the files in `async_setup_entry`, before the database opens. `async_migrate_entry` does not run
  for an entry that is added again, so files kept from a deleted one would be missed.
- With more than one entry, check and rename under one lock: Home Assistant sets them up at the same
  time.
- Rename the whole folder. The database's journal and its copies from before upgrades are next to it.
- With files in both places, or when the rename fails, raise a `ConfigEntryError` and change nothing.
  Never open a new, empty database instead.
- Refuse an old folder that is a link (`is_symlink()`): its target may not be mounted. Otherwise it is
  missing only when `iterdir()` raises `FileNotFoundError`; `exists()` can be False for a folder that
  cannot be read.
- Then raise the entry's version, so an older release refuses it and does not start with an empty
  database.

## Reading and writing

A store has two halves. The database's own calls are plain synchronous Python on one
connection. `DatabaseAccess` runs them in the executor, one at a time:

```python
from ._kit.database import DatabaseAccess
from ._kit.rows import Table, eq, integer, schema, text, time, upgrades
from ._kit.sqlite import open_database

class Database:                                      # synchronous, in the executor
    def __init__(self, path: Path) -> None:
        self.path = path

    def open(self) -> None:
        self.conn = open_database(self.path, SCHEMA_VERSION, schema(PLANTS), upgrades(PLANTS))

    def close(self) -> None:
        self.conn.close()

    def plants(self) -> list[dict[str, Any]]:
        return PLANTS.select(self.conn, None, "room, name")


class PlantsStore:
    def __init__(self, hass: HomeAssistant, path: Path) -> None:
        self.db = Database(path)
        self.access = DatabaseAccess(hass, name=path.name, path=str(path))

    async def async_plants(self) -> list[dict[str, Any]]:
        return await self.access.run(self.db.plants)          # a read

    async def async_add(self, plant: Plant) -> None:
        await self.access.write(self.db.add, plant)           # a write, alone
```

A new component with the feature starts with this in `database.py` (one example table to
replace), opened and closed in `__init__.py`, with `backup.py` and the file kept on removal.

Calls wait for each other because they share the connection: Python's `sqlite3` mixes up the rows
of two threads that run the same query on one connection. A slow query holds up the others, so
keep network requests and other slow work out of `run`.

The store lives as long as the config entry:

```python
store = PlantsStore(hass, data_folder(hass, DOMAIN) / "plants.db")
await store.access.run(store.db.open)
entry.async_on_unload(lambda: store.access.close(store.db.close))   # waits for running calls
entry.runtime_data = store
```


When the disk is full or read-only, the user sees Home Assistant's own translated error, naming
the file. The log gets no `sqlite3.OperationalError`.

## Backups

A backup that copies the file in the middle of a write gets a broken database. One line as the
integration's `backup.py` makes writes wait while Home Assistant copies the files:

```python
async_pre_backup, async_post_backup = hold_writes_during_backup(
    DOMAIN, lambda entry: entry.runtime_data.access
)
```

A file the integration writes itself, not through SQLite, needs the same care. Write a temp file
in the same folder, then `os.replace` it. A crash then leaves the old file or the new one, never
half of one.

## Trying it

One test checks the whole definition. A database is made at every older version, with a row in
each table, then upgraded. It must have the schema of a new one:

```python
def test_older_databases_upgrade_to_the_current_schema(tmp_path: Path) -> None:
    assert upgrade_differences(tmp_path, SCHEMA_VERSION, ITEMS, HISTORY) == []
```

When rows are read into a dataclass, test that the dataclass and the table have the same fields:
`ITEMS.fields == tuple(f.name for f in fields(Item))`. A field missing from the table would not
be stored.

<!-- agents -->
- `_kit/database.py` (`DatabaseAccess`: executor, one call at a time), `sqlite.py`
  (`open_database`: versions, upgrades), `rows.py` (tables as Python), `backup.py` (writes wait during a backup).
- The file is `data_folder(hass, DOMAIN) / "<name>.db"` (`remove.py`: `.storage/<domain>/`), also
  listed in `kept`. Other records go there too; what can be made again goes into `.cache/<domain>/`.
- Never name a Store just `<domain>`: its file would be where the folder goes.
- Files kept elsewhere move in `async_setup_entry`, before the database opens: rename the whole
  folder, stop with a `ConfigEntryError` when it is a link, both places have files or the rename
  fails, then raise the entry's version. It needs the flow's `VERSION` raised and an
  `async_migrate_entry` that returns True for the old one and leaves it. The old folder is missing
  only when `iterdir()` raises `FileNotFoundError`, not when `exists()` is False. With more than one
  entry, check and rename under one lock.
- A new component has `database.py` (one example table, the store, `database_path`), `backup.py`,
  the open and close in `__init__.py`, `kept` on removal and the file's facts in diagnostics.
- A feature added later brings none of that: write `backup.py` yourself (no test asks for it):
  `async_pre_backup, async_post_backup = hold_writes_during_backup(DOMAIN, lambda e:
  e.runtime_data.access)`.
- Every database call goes through `DatabaseAccess.run` (reads) or `.write`, never in the event
  loop. Never use the connection around it, such as with `hass.async_add_executor_job`: two threads
  on one connection get each other's rows. Slow work beside the database does not go into `run`.
- The connection is autocommit: a write of several statements runs `BEGIN`/`COMMIT` in one call.
  `writing()` holds the write lock across several `run` calls; it opens no transaction.
- Bump the schema version for every change older code would misread (a changed or added column);
  a new table or index needs none, as the schema runs on every open.
- A test opens the previous format, and `upgrade_differences(tmp_path, SCHEMA_VERSION, *tables)`
  stays `[]`.
- A `time` column takes timezone-aware datetimes only (a naive one raises `TypeError`), also in
  `Q` values; a `day` column loads as a `date`.
- Values go into `Q(...)`, `eq(...)` and `one_of(...)` as parameters, never into the SQL text.
- `SchemaTooNew` (a database from a newer release) is a plain `sqlite3.DatabaseError`: catch it and
  raise a translated error.
- After `close`, calls raise `DatabaseClosed`, which needs `exceptions.database_closed` in
  `translations/en.json` (a kit test asks for it).
- Upgrade copies (`<name>.schema<old>.<time>.db`) stay until someone deletes them: they are the way
  back from an upgrade.
- A backup waits at most 30 s (`HOLD_WAIT`) for a running write, then copies without the hold.
- Keep the rollback journal, not WAL: the backup relies on the whole database being in one file.
- Files the integration writes itself: a temp file in the same folder, then `os.replace`.
<!-- /agents -->
