import os
import shutil
import subprocess
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
BACKUP = ROOT / "deploy" / "backup" / "backup.sh"
RESTORE = ROOT / "deploy" / "backup" / "restore.sh"


def _client(dbname: str):
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        port=os.environ.get("POSTGRES_PORT", "5432"),
        user=os.environ.get("POSTGRES_USER", "qr"),
        password=os.environ.get("POSTGRES_PASSWORD", "qr"),
        dbname=dbname,
        autocommit=True,
    )


@pytest.fixture
def probe_database():
    if shutil.which("pg_dump") is None or shutil.which("pg_restore") is None:
        pytest.skip("postgresql client tools are not installed")
    name = f"qr_restore_{os.getpid()}"
    admin = _client("qr")
    admin.execute(f'DROP DATABASE IF EXISTS "{name}"')
    admin.execute(f'CREATE DATABASE "{name}"')
    admin.close()
    try:
        yield name
    finally:
        admin = _client("qr")
        admin.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s",
            (name,),
        )
        admin.execute(f'DROP DATABASE IF EXISTS "{name}"')
        admin.close()


def _run(script: Path, env: dict[str, str]) -> None:
    completed = subprocess.run(
        ["sh", str(script)],
        check=False,
        env=env,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr or completed.stdout


def test_postgres_and_storage_backup_roundtrip(probe_database, tmp_path):
    storage = tmp_path / "storage"
    storage.mkdir()
    (storage / "probe.txt").write_text("phase1-marker", encoding="utf-8")
    backups = tmp_path / "backups"
    backups.mkdir()

    with _client(probe_database) as conn:
        conn.execute("CREATE TABLE backup_probe (id integer PRIMARY KEY, note text)")
        conn.execute("INSERT INTO backup_probe (id, note) VALUES (1, 'phase1')")

    env = os.environ.copy()
    env.update(
        {
            "POSTGRES_DB": probe_database,
            "POSTGRES_USER": os.environ.get("POSTGRES_USER", "qr"),
            "POSTGRES_PASSWORD": os.environ.get("POSTGRES_PASSWORD", "qr"),
            "POSTGRES_HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            "POSTGRES_PORT": os.environ.get("POSTGRES_PORT", "5432"),
            "STORAGE_LOCAL_ROOT": str(storage),
            "BACKUP_DIR": str(backups),
            "BACKUP_RETENTION_DAYS": "3650",
        }
    )
    _run(BACKUP, env)

    with _client(probe_database) as conn:
        conn.execute("DROP TABLE backup_probe")
    (storage / "probe.txt").unlink()

    _run(RESTORE, env)

    with _client(probe_database) as conn:
        note = conn.execute("SELECT note FROM backup_probe WHERE id = 1").fetchone()[0]
    assert note == "phase1"
    assert (storage / "probe.txt").read_text(encoding="utf-8") == "phase1-marker"
