import sqlite3
from contextlib import closing
from pathlib import Path

from .config import DB_PATH, ROOT


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize(path: Path = DB_PATH) -> dict[str, int]:
    sql = (ROOT / "shop" / "shop.sql").read_text(encoding="utf-8")
    # SQLite requires the parent table to exist even with deferred checks.
    # Move certificate inserts before COMMIT in memory only.
    lines = sql.splitlines()
    certificates = [line for line in lines if line.startswith('INSERT INTO "certificates"')]
    lines = [line for line in lines if line not in certificates]
    commit = lines.index("COMMIT;")
    lines[commit:commit] = certificates
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=False)
    try:
        with closing(connect(path)) as db:
            db.executescript("\n".join(lines))
            if db.in_transaction or db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("Incomplete import or invalid foreign keys")
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("SQLite integrity check failed")
            tables = ("customers", "courses", "orders", "refunds", "certificates")
            return {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables}
    except Exception:
        path.unlink()
        raise


if __name__ == "__main__":
    try:
        print(initialize())
    except FileExistsError:
        raise SystemExit(f"Database already exists: {DB_PATH}")
