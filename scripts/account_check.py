"""Local read-only diagnostic. Never asks for a password or prints a database URL."""

import os
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

from app.auth.identity import email_key

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / ".aura-workspace"


def workspace_marker(conn):
    if not inspect(conn).has_table("workspace_identity"):
        return None
    return conn.scalar(text("SELECT marker FROM workspace_identity WHERE id=1"))


def verify_workspace(url, pin=PIN, *, initialize=False):
    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.connect() as conn:
            marker = workspace_marker(conn)
        if not marker:
            return False
        if initialize and not pin.exists():
            try:
                with pin.open("x", encoding="ascii") as out:
                    out.write(marker + "\n")
            except FileExistsError:
                pass
        return not pin.exists() or pin.read_text(encoding="ascii").strip() == marker
    finally:
        engine.dispose()


def diagnose(conn, address, *, pin=PIN):
    if conn.dialect.name == "postgresql":
        conn.execute(text("SET TRANSACTION READ ONLY"))
        database, schema = conn.execute(
            text("SELECT current_database(),current_schema()")
        ).one()
        print(
            f"Connected to PostgreSQL database {database}, schema {schema} on {conn.engine.url.host or 'local host'} port {conn.engine.url.port or 5432}."
        )
    else:
        print(
            "Connected to",
            conn.dialect.name,
            "database",
            Path(conn.engine.url.database or "memory").name,
        )
    tables = set(inspect(conn).get_table_names())
    marker = workspace_marker(conn)
    if pin.exists() and pin.read_text(encoding="ascii").strip() != marker:
        print(
            "WARNING - This is a different database from the saved workspace. Stop and check DATABASE_URL and the PostgreSQL volume."
        )
    elif marker:
        print("Workspace reference", marker[:10])
    if "users" not in tables:
        print(
            "No users table in this database. Check the database and schema before creating an account."
        )
        return []
    key = email_key(address)
    if "email_key" in {c["name"] for c in inspect(conn).get_columns("users")}:
        rows = conn.execute(
            text(
                "SELECT id,email,created_at FROM users WHERE email_key=:key ORDER BY id"
            ),
            {"key": key},
        )
    else:
        # Before the migration the lookup column does not exist yet.
        rows = conn.execute(text("SELECT id,email,created_at FROM users ORDER BY id"))
    matches = [row for row in rows if email_key(row.email) == key]
    if not matches:
        print(
            "No matching email in this database. Check the original spelling, database, schema, volume and backups before registering."
        )
    if len(matches) > 1:
        print(
            "Older accounts share this address. Sign in with the exact spelling shown for the workspace containing your files. No data has been merged."
        )
    for row in matches:
        print(f"Account #{row.id}   {row.email}   created {row.created_at}")
        for table in ("documents", "conversations", "memories", "study_goals"):
            if table in tables:
                count = conn.scalar(
                    text(f"SELECT count(*) FROM {table} WHERE user_id=:uid"),
                    {"uid": row.id},
                )
                print(f"  {table}   {count}")
        if "documents" in tables:
            paths = conn.scalars(
                text("SELECT file_path FROM documents WHERE user_id=:uid"),
                {"uid": row.id},
            )
            missing = sum(not (ROOT / path).is_file() for path in paths if path)
            if missing:
                print(
                    "  Missing original files",
                    missing,
                    "- check the original upload folder and backups.",
                )
    return [r.id for r in matches]


def main():
    os.chdir(ROOT)
    from app.core.config import settings

    print("Private local report. Keep this output on your device.")
    if "DATABASE_URL" in os.environ:
        print("A shell DATABASE_URL overrides the .env file.")
    address = input("Account email (never enter your password): ").strip()
    if not address or "@" not in address:
        print("Enter an email to check.")
        return 1
    engine = create_engine(settings.DATABASE_URL, hide_parameters=True)
    try:
        with engine.connect() as conn:
            return 0 if diagnose(conn, address) else 2
    except Exception:
        print(
            "Could not inspect the selected database. Verify PostgreSQL access and the current configuration."
        )
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
