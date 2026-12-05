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

    **Not for** small settings read whole: Home Assistant's `Store` keeps those in `.storage/`.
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

A `NOT NULL` column added later needs a `DEFAULT`.

A user may go back a release, so an older version never misreads what a newer one wrote. The
same goes for the integration's [other data](../release.md#going-back-a-release).

## Rows

```python
conn.execute(ITEMS.upsert("id"), ITEMS.row(item))      # a dict, or a dataclass's fields
ITEMS.select(conn, eq(done=False) & Q("due_at < ?", now), "due_at", limit=10)   # dicts
ITEMS.count(conn, eq(done=True))
ITEMS.update(conn, {"done": True, "due_at": None}, eq(id=item_id))   # rows changed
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

Pieces combine with `&` and `|`. Their values are converted the way the columns store them.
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

## Reading and writing

A store has two halves. The database's own calls are plain synchronous Python on one
connection. `DatabaseAccess` runs each of them in the executor and writes one at a time:

```python
from ._kit.database import DatabaseAccess
from ._kit.rows import Table, eq, integer, schema, text, time, upgrades
from ._kit.sqlite import open_database

class Database:                                      # synchronous, in the executor
    def __init__(self, path: Path) -> None:
        self.path = path

    def open(self) -> None:
        self.conn = open_database(self.path, VERSION, schema(PLANTS), upgrades(PLANTS))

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

The store lives as long as the config entry:

```python
store = PlantsStore(hass, Path(hass.config.path(DOMAIN, "plants.db")))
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
- The schema version goes up with every change older code would misread, and a test opens the
  previous format.
- `_kit/database.py`: `DatabaseAccess(hass, name=, path=)` is for a store with its own database
  file.
- `DatabaseAccess` runs every call in the executor, never in the event loop.
- `DatabaseAccess` runs one write at a time.
- `DatabaseAccess.close` waits for running calls.
- `DatabaseAccess` raises disk failures, full or read-only, as Home Assistant's translated errors
  naming `path`.
- `_kit/backup.py`: `hold_writes_during_backup` is the integration's `backup.py`. Writes are held
  while Home Assistant copies the files.
- A backup waits at most 30 s for a running write, then goes ahead with a warning rather than
  fail the user's backup.
- An entry unloaded during a backup closes its database without waiting for the backup's end.
  Closing lets the hold go, or the backup does not take it.
- The backup's end releases exactly the databases it held.
- Files the integration writes itself: a temp file in the same folder, then `os.replace`.
- `_kit/rows.py` is standard library only, plain SQL underneath, as fast as SQL written by hand.
- `_kit/rows.py` declares the tables once: `Table`, the columns `text`, `integer`, `real`,
  `time`, `day`, `flag`, `json`, `.added(version)` and `indexes`.
- `schema(...)` and `upgrades(...)` of the tables go to `open_database`.
- Rows are written with `row()` and `insert` or `upsert`, changed with `update()`, and read with
  `select()`.
- Filters are `Q("col < ?", value)`, `eq(...)` and `one_of(...)`. Values go in as parameters,
  never in the SQL text.
- The tests keep `upgrade_differences(tmp_path, SCHEMA_VERSION, *tables) == []`.
- `_kit/sqlite.py`: `open_database(path, version, schema, upgrades)` opens the integration's
  SQLite file.
- The schema version is in `PRAGMA user_version`.
- An older database is copied next to it, then upgraded in one transaction.
- A newer database is refused untouched.
- The connection uses the rollback journal and full sync, so the whole database is always in its
  one file.
- `database_info` gives diagnostics and system health the file, its size and its version.
<!-- /agents -->
