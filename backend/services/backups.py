import sqlite3
from contextlib import closing
from pathlib import Path

from ..config import DATA, DB_FILE

def backup(name):
    path = DATA / "backups" / name
    with closing(sqlite3.connect(DB_FILE, timeout=15)) as source, closing(sqlite3.connect(path)) as target:
        source.backup(target)
    return path

def restore(name):
    if Path(name).name != name or not name.startswith("foodbridge-") or not name.endswith(".db"):
        raise ValueError("Choose a named Food Bridge backup from the backups folder.")
    path = DATA / "backups" / name
    if not path.is_file():
        raise FileNotFoundError(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as source:
        if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Backup failed the SQLite integrity check.")
        if source.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise ValueError("Backup schema version is incompatible.")
        if not source.execute("SELECT 1 FROM sqlite_master WHERE name = 'donations'").fetchone():
            raise ValueError("Backup does not contain the Food Bridge schema.")
        with closing(sqlite3.connect(DB_FILE, timeout=3)) as target:
            source.backup(target)
            with target:
                target.execute("UPDATE refresh_tokens SET revoked_at = CURRENT_TIMESTAMP, replaced_by = NULL")
                target.execute("UPDATE password_resets SET used_at = CURRENT_TIMESTAMP WHERE used_at IS NULL")
