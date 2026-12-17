"""Idempotent database migration runner supporting fresh and pre-Alembic volumes."""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.database import engine

logger = logging.getLogger(__name__)

MIGRATION_ADVISORY_LOCK_KEY = 84120931


def _reconcile_postgres_schema(conn) -> None:
    """Bring an existing PostgreSQL schema into exact parity with revision 0001."""
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                jti VARCHAR(64) PRIMARY KEY,
                expires_at TIMESTAMPTZ NOT NULL
            )
            """
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_revoked_tokens_expires_at ON revoked_tokens (expires_at)"))

    # Ensure optimal composite sort index matches list_tasks ordering (no Incremental Sort)
    idx_def = conn.execute(
        text(
            "SELECT indexdef FROM pg_indexes "
            "WHERE schemaname = current_schema() AND indexname = 'ix_tasks_user_completed_created'"
        )
    ).scalar_one_or_none()
    if idx_def is None or "created_at DESC" not in idx_def or "id DESC" not in idx_def:
        conn.execute(text("DROP INDEX IF EXISTS ix_tasks_user_completed_created"))
        conn.execute(
            text(
                "CREATE INDEX ix_tasks_user_completed_created "
                "ON tasks (user_id, is_completed, created_at DESC, id DESC)"
            )
        )

    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_tasks_user_due_date ON tasks (user_id, due_date)"))

    # Align column server defaults with revision 0001 and ORM models
    for ddl in (
        "ALTER TABLE categories ALTER COLUMN color SET DEFAULT '#2563eb'",
        "ALTER TABLE tasks ALTER COLUMN priority SET DEFAULT 'medium'",
        "ALTER TABLE tasks ALTER COLUMN status SET DEFAULT 'todo'",
        "ALTER TABLE tasks ALTER COLUMN is_completed SET DEFAULT false",
        "ALTER TABLE subtasks ALTER COLUMN is_completed SET DEFAULT false",
    ):
        conn.execute(text(ddl))

    # Convert pre-Alembic unique indexes on users into standard UNIQUE constraints matching 0001
    for conname, idxname, colname in (
        ("users_username_key", "ix_users_username", "username"),
        ("users_email_key", "ix_users_email", "email"),
    ):
        has_con = conn.execute(
            text(
                "SELECT 1 FROM pg_constraint "
                "WHERE conrelid = 'users'::regclass AND conname = :conname"
            ),
            {"conname": conname},
        ).first()
        if not has_con:
            has_idx = conn.execute(
                text(
                    "SELECT 1 FROM pg_indexes "
                    "WHERE schemaname = current_schema() AND indexname = :idxname"
                ),
                {"idxname": idxname},
            ).first()
            try:
                with conn.begin_nested():
                    if has_idx:
                        conn.execute(
                            text(f"ALTER TABLE users ADD CONSTRAINT {conname} UNIQUE USING INDEX {idxname}")
                        )
                    else:
                        conn.execute(text(f"ALTER TABLE users ADD CONSTRAINT {conname} UNIQUE ({colname})"))
            except IntegrityError as exc:
                logger.warning("Skipping %s constraint reconciliation on legacy data: %s", conname, exc)

    # Drop redundant single-column indexes superseded by primary/composite keys
    for redundant in (
        "ix_users_id",
        "ix_categories_id",
        "ix_categories_user_id",
        "ix_tasks_id",
        "ix_tasks_user_id",
        "ix_tasks_due_date",
        "ix_subtasks_id",
    ):
        conn.execute(text(f"DROP INDEX IF EXISTS {redundant}"))

    # Add functional unique indexes and table-scoped CHECK constraints safely on legacy data
    for stmt in (
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_username_lower ON users (lower(username))",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_lower ON users (lower(email))",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_categories_user_name_lower ON categories (user_id, lower(name))",
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conrelid = 'categories'::regclass AND conname = 'ck_categories_color_hex'
            ) THEN
                ALTER TABLE categories ADD CONSTRAINT ck_categories_color_hex
                    CHECK (length(color) = 7 AND substr(color, 1, 1) = '#');
            END IF;
        END $$;
        """,
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conrelid = 'tasks'::regclass AND conname = 'ck_tasks_priority'
            ) THEN
                ALTER TABLE tasks ADD CONSTRAINT ck_tasks_priority
                    CHECK (priority IN ('low', 'medium', 'high'));
            END IF;
        END $$;
        """,
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conrelid = 'tasks'::regclass AND conname = 'ck_tasks_status'
            ) THEN
                ALTER TABLE tasks ADD CONSTRAINT ck_tasks_status
                    CHECK (status IN ('todo', 'in_progress', 'done'));
            END IF;
        END $$;
        """,
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conrelid = 'tasks'::regclass AND conname = 'ck_tasks_status_completed_sync'
            ) THEN
                ALTER TABLE tasks ADD CONSTRAINT ck_tasks_status_completed_sync
                    CHECK ((status = 'done' AND is_completed = true) OR (status <> 'done' AND is_completed = false));
            END IF;
        END $$;
        """,
    ):
        try:
            with conn.begin_nested():
                conn.execute(text(stmt))
        except IntegrityError as exc:
            logger.warning("Skipping optional schema hardening step on legacy data: %s", exc)


def _reconcile_sqlite_schema(conn) -> None:
    """Bring an existing pre-Alembic SQLite database into parity with revision 0001."""
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                jti VARCHAR(64) PRIMARY KEY,
                expires_at DATETIME NOT NULL
            )
            """
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_revoked_tokens_expires_at ON revoked_tokens (expires_at)"))
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_tasks_user_completed_created "
            "ON tasks (user_id, is_completed, created_at DESC, id DESC)"
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_tasks_user_due_date ON tasks (user_id, due_date)"))
    for stmt in (
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_username_lower ON users (lower(username))",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_lower ON users (lower(email))",
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_categories_user_name_lower ON categories (user_id, lower(name))",
    ):
        try:
            conn.execute(text(stmt))
        except IntegrityError as exc:
            logger.warning("Skipping optional SQLite unique index on legacy data: %s", exc)


def _run_migrations_locked(cfg: Config) -> None:
    insp = inspect(engine)
    existing_tables = set(insp.get_table_names())
    if "users" in existing_tables and "alembic_version" not in existing_tables:
        with engine.begin() as conn:
            if engine.dialect.name == "postgresql":
                _reconcile_postgres_schema(conn)
            elif engine.dialect.name == "sqlite":
                _reconcile_sqlite_schema(conn)
        command.stamp(cfg, "0001_initial_schema")
    elif "users" in existing_tables and engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            _reconcile_postgres_schema(conn)

    command.upgrade(cfg, "head")


def run_migrations() -> None:
    alembic_ini = Path(__file__).resolve().parent.parent / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(alembic_ini.parent / "alembic"))

    if engine.dialect.name == "postgresql":
        with engine.connect() as lock_conn:
            lock_conn.execute(text("SELECT pg_advisory_lock(:k)"), {"k": MIGRATION_ADVISORY_LOCK_KEY})
            try:
                _run_migrations_locked(cfg)
            finally:
                lock_conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": MIGRATION_ADVISORY_LOCK_KEY})
    else:
        _run_migrations_locked(cfg)


if __name__ == "__main__":
    run_migrations()
