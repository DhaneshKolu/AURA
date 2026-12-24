"""Stop the AURA stack first. Save PostgreSQL and uploads before applying migrations."""

import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, make_url

from scripts.account_check import PIN, ROOT, verify_workspace, workspace_marker


def binary(name):
    path = shutil.which(name)
    if path:
        return Path(path)
    if os.name == "nt":
        root = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
        for version in sorted(
            root.glob("*"),
            key=lambda p: int(p.name) if p.name.isdigit() else 0,
            reverse=True,
        ):
            executable = version / "bin" / (name + ".exe")
            if executable.is_file():
                return executable
    raise RuntimeError(f"Install PostgreSQL client tools or put {name} on PATH.")


def backup(url, root=ROOT, base=None):
    source = make_url(url)
    if source.get_backend_name() != "postgresql" or not source.database:
        raise RuntimeError(
            "This backup helper requires the PostgreSQL database used by AURA."
        )
    dump, restore = binary("pg_dump"), binary("pg_restore")
    base = base or Path.home() / "AURA-backups"
    directory = base / (
        datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
    )
    directory.mkdir(parents=True, mode=0o700)
    env = os.environ.copy()
    if source.password is not None:
        env["PGPASSWORD"] = source.password
    # Use libpq's connection parser with the same host, port, role and options.
    # Passwords must never appear in process arguments.
    if source.query:
        allowed = {
            "sslmode",
            "sslrootcert",
            "sslcert",
            "sslkey",
            "connect_timeout",
            "application_name",
        }
        if not set(source.query).issubset(allowed):
            raise RuntimeError(
                "Custom database settings require a manual backup before migration."
            )
    target = URL.create(
        "postgresql",
        username=source.username,
        host=source.host,
        port=source.port,
        database=source.database,
        query=source.query,
    )
    archive = directory / "workspace.dump"
    subprocess.run(
        [
            dump,
            "--no-password",
            "--format=custom",
            "--file",
            archive,
            "--dbname",
            target.render_as_string(hide_password=False),
        ],
        env=env,
        check=True,
    )
    subprocess.run([restore, "--list", archive], check=True, stdout=subprocess.DEVNULL)
    uploads = root / "storage" / "documents"
    if uploads.exists():
        shutil.copytree(uploads, directory / "documents")
    return directory


def main():
    os.chdir(ROOT)
    from app.core.config import settings
    from scripts.study_desk import db_current

    url = settings.DATABASE_URL
    try:
        engine = create_engine(url, hide_parameters=True)
        try:
            with engine.connect() as conn:
                if (
                    not inspect(conn).has_table("users")
                    or conn.scalar(text("SELECT id FROM users LIMIT 1")) is None
                ):
                    print(
                        "No existing accounts found. Verify DATABASE_URL and the original PostgreSQL volume. Use the fresh install guide only for a new workspace."
                    )
                    return 1
                marker = workspace_marker(conn)
                if PIN.exists() and PIN.read_text(encoding="ascii").strip() != marker:
                    print(
                        "Different database detected. Check the account report before upgrading."
                    )
                    return 1
        finally:
            engine.dispose()
        if not db_current(url):
            print("Backing up PostgreSQL and local uploads...")
            folder = backup(url)
            print("Keep this private backup safe:", folder, flush=True)
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"], check=True
            )
        if not db_current(url) or not verify_workspace(url, initialize=True):
            print("Database verification failed. Do not create a new account.")
            return 1
        print("Account migration is current. Start AURA and sign in.")
        return 0
    except RuntimeError as exc:
        print(str(exc))
    except Exception:
        print(
            "Backup or upgrade failed. Check the selected database, PostgreSQL tools and available storage. Do not remove your current database."
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
