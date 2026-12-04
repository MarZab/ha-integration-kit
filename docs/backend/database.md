---
title: A database
feature: database
---

# A database

Source: [_kit/sqlite.py][], [_kit/database.py][], [_kit/backup.py][] · tests:
[tests/kit/test_sqlite.py][], [tests/kit/test_database.py][]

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
a warning rather than fail the user's backup.

Files the integration writes itself (not through SQLite): write a temp file in the same folder,
then `os.replace` it, so a crash leaves the old file or the new one, never half of one.

<!-- agents -->
- `_kit/database.py`: `DatabaseAccess(hass, name=, path=)` for a store with its own database
  file (executor calls, one write at a time, held during a backup for at most 30 s of a running
  write, close waits for running calls; disk failures raised as Home Assistant's translated
  errors naming `path`); with `_kit/backup.py` (`hold_writes_during_backup`) as the
  integration's `backup.py`. Files it writes itself: temp file in the same folder, then
  `os.replace`.
- `_kit/sqlite.py`: `open_database(path, version, schema, upgrades)` opens the integration's
  SQLite file: schema version in `PRAGMA user_version`, an older database copied next to it and
  then upgraded in one transaction, a newer one refused untouched; rollback journal and full
  sync. `database_info` for diagnostics and system health.
<!-- /agents -->
