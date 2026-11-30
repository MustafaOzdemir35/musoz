"""SQLite bağlantısı ve şema kurulumu."""
from __future__ import annotations

import sqlite3
from pathlib import Path

SEMA_SURUMU = 1
_SEMA = Path(__file__).with_name("sema.sql")


def baglan(yol: str | Path = ":memory:") -> sqlite3.Connection:
    con = sqlite3.connect(str(yol))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    surum = con.execute("PRAGMA user_version").fetchone()[0]
    if surum < SEMA_SURUMU:
        con.executescript(_SEMA.read_text(encoding="utf-8"))
        con.execute(f"PRAGMA user_version = {SEMA_SURUMU}")
        con.commit()
    return con
