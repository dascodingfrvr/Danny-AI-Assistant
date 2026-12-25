# Database

Ducky stores local application data in one SQLite file. The default path is `data/ducky.db` inside the project directory. Set `DUCKY_DATABASE_PATH` to move that file. Relative paths are resolved from the project root.

Environment settings and database rows are different. `DUCKY_APP_NAME` names the assistant. The `user_profiles` table stores the person's display name.

## Schema

### `user_profiles`

One row for this computer, enforced by a unique `singleton_key` of `local`.

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key. |
| `singleton_key` | string(16) | Unique. Server default `local`. |
| `display_name` | string(80) | Required. A check constraint rejects a blank name. |
| `created_at` | timezone-aware datetime | Stored through the application as UTC. |
| `updated_at` | timezone-aware datetime | Changed when the display name changes. |

SQLite does not keep a timezone on native datetime values. The `UtcDateTime` column type rejects naive values on write and returns UTC on read.

## Connections

Each engine enables `PRAGMA foreign_keys=ON` and `PRAGMA journal_mode=WAL`. Sessions use `NullPool`, so a connection is opened for a session and closed with it. `session_scope` commits when the block finishes and rolls back when an exception leaves the block.

Repositories flush. They do not commit. A failed uniqueness race on `singleton_key` rolls back only the savepoint used for the insert.

## Migrations

Revisions live in `alembic/versions`. From `D:\DuckyAssistant`:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

`app/database/migrate.py` runs the same upgrade from Python. It points Alembic at the database in the `Settings` object for the duration of the command.

To create a revision after changing a model:

```powershell
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe the change"
```

Review the generated file before applying it. Autogenerate compares the models with the database URL currently selected by `DUCKY_DATA_DIR` and `DUCKY_DATABASE_PATH`.
