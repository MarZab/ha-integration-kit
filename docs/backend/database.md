---
title: A database
feature: database
---

# A database

Source: [_kit/sqlite.py][], [_kit/rows.py][], [_kit/database.py][], [_kit/backup.py][] · tests:
[tests/kit/test_sqlite.py][], [tests/kit/test_rows.py][], [tests/kit/test_database.py][]

Some integrations keep real data of their own: years of readings, a household's tasks with
their history. That data has to survive everything a Home Assistant install goes through:
an upgrade that changes the schema, a downgrade after a bad release, a backup taken in the
middle of a write, a full disk. The `database` feature handles those, so the integration only
writes its queries.

!!! when "When to use it"
    **Use it** when the integration's data is its own and grows: rows you query by date, history
    you keep.

    **Not for** small settings read whole (Home Assistant's `Store`, JSON in `.storage/`), or data
    polled from a device.

## Opening it

`open_database(path, version, schema, upgrades)` opens the SQLite file at the schema version the
code knows:

```python
SCHEMA_VERSION = 3
SCHEMA = "CREATE TABLE IF NOT EXISTS entries (...); CREATE INDEX IF NOT EXISTS ...;"
UPGRADES = {2: "ALTER TABLE entries ADD COLUMN amount_ml INTEGER;", 3: "..."}  # from v-1 to v

conn = open_database(path, SCHEMA_VERSION, SCHEMA, UPGRADES)   # in the executor
```

- A new file gets `SCHEMA`. `SCHEMA` runs on every open, so a new table or index needs no new
  version; a changed column does.
- An older file is **copied next to itself first**, then upgraded in one transaction: if the
  upgrade fails, nothing changed, and the copy is there anyway.
- A newer file (someone went back to an older release) is **refused untouched**, with an error
  that says which version wrote it. An older version never misreads newer data.
- The schema version is kept in `PRAGMA user_version`; the journal is the rollback journal
  with full sync, so the whole database is always in its one file.

`database_info(path)` gives diagnostics and system health the file, its size and its version.

## Tables and rows

Declare the tables once in Python with `_kit/rows.py`, and the schema, the upgrades, the
column lists and the conversion of every row come from them. Standard library only, plain SQL
underneath, as fast as writing it by hand:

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

conn.execute(ITEMS.upsert("id"), ITEMS.row(item))      # a dict, or a dataclass's fields
ITEMS.select(conn, eq(done=False) & Q("due_at < ?", now), "due_at", limit=10)   # dicts
ITEMS.count(conn, eq(done=True))
```

- **A column** is its name, its SQL as it goes into `CREATE TABLE` (`"TEXT NOT NULL"`), how a
  value is stored and loaded (`text`, `integer`, `real`, `time`, `day`, `flag`, `json`, or a
  `Column` of your own) and the schema version that added it (`.added(v)`; a table has `since`).
- **Upgrades** come from those versions: a column added later is `ALTER TABLE ... ADD COLUMN`
  for older files, a table added later is created whole. A changed column (another type, a new
  `NOT NULL`) still needs SQL of its own. A `NOT NULL` column added later needs a `DEFAULT`.
- **Rows:** `row()` takes a dict or a dataclass; `insert()`, `insert("INSERT OR REPLACE")` and
  `upsert(key, keep=[...])` write a whole row, so a missing value is written as NULL (a column's
  `DEFAULT` only fills older rows). `without("ics")` is the table for statements that leave some
  columns alone. `select()` returns dicts.
- **Where:** `Q("due_at < ?", now)` is a piece of SQL with its values, stored the way columns
  store them; pieces combine with `&` and `|`. `eq(owner=x, deleted_at=None)` and
  `one_of("kind", kinds)` build the common ones. Values always go in as parameters, never into
  the SQL text.
- **Other queries** (`UNION ALL`, `json_each`, `GROUP BY`) stay SQL, using `cols` for the column
  list and `load()` for the rows.

One test checks the whole definition: a database made at every older version, with a row in each
table, then upgraded, must have the schema of a new one.

```python
def test_older_databases_upgrade_to_the_current_schema(tmp_path: Path) -> None:
    assert upgrade_differences(tmp_path, SCHEMA_VERSION, ITEMS, HISTORY) == []
```

When rows are read into a dataclass, test that the dataclass and the table have the same fields
(`ITEMS.fields == tuple(f.name for f in fields(Item))`): a field missing from the table would
not be stored.

## Reading and writing

`DatabaseAccess` runs every call in the executor (never in the event loop) and writes one at a
time:

```python
self.access = DatabaseAccess(hass, name=self.db.path.name, path=str(self.db.path))

entries = await self.access.run(self.db.entries, day)       # a read
await self.access.write(self.db.add, record)                 # a write, alone
await self.access.close(self.db.close)                       # waits for running calls
```

When the disk is full or read-only, the error the user sees is Home Assistant's own translated
one, naming the file, not an `sqlite3.OperationalError` in the log.

## Backups

A backup that copies the file in the middle of a write gets a broken database. One line as the
integration's `backup.py` stops that: writes wait while Home Assistant copies the files.

```python
async_pre_backup, async_post_backup = hold_writes_during_backup(
    DOMAIN, lambda entry: entry.runtime_data.access
)
```

If a write is still running, the backup waits for it at most 30 seconds, then goes ahead with
a warning rather than fail the user's backup. An entry unloaded during the backup closes its
database without waiting for the backup's end: closing lets the hold go (or the backup does not
take it), and the backup's end releases exactly the databases it held.

Files the integration writes itself (not through SQLite): write a temp file in the same folder,
then `os.replace` it, so a crash leaves the old file or the new one, never half of one.

<!-- agents -->
- `_kit/database.py`: `DatabaseAccess(hass, name=, path=)` for a store with its own database
  file (executor calls, one write at a time, held during a backup for at most 30 s of a running
  write, close waits for running calls; disk failures raised as Home Assistant's translated
  errors naming `path`); with `_kit/backup.py` (`hold_writes_during_backup`) as the
  integration's `backup.py`. Files it writes itself: temp file in the same folder, then
  `os.replace`.
- `_kit/rows.py`: declare the tables once (`Table`, columns `text`/`integer`/`real`/`time`/
  `day`/`flag`/`json`, `.added(version)`, `indexes`) and pass `schema(...)` and `upgrades(...)`
  to `open_database`; write with `row()` and `insert`/`upsert`, read with `select()`, filter
  with `Q("col < ?", value)`, `eq(...)`, `one_of(...)` (values as parameters, never in the SQL
  text). Keep `upgrade_differences(tmp_path, SCHEMA_VERSION, *tables) == []` in the tests.
- `_kit/sqlite.py`: `open_database(path, version, schema, upgrades)` opens the integration's
  SQLite file: schema version in `PRAGMA user_version`, an older database copied next to it and
  then upgraded in one transaction, a newer one refused untouched; rollback journal and full
  sync. `database_info` for diagnostics and system health.
<!-- /agents -->
