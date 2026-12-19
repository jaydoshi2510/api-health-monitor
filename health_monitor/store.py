"""Persist check results to SQLite and export/report summaries."""
from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .checker import CheckResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    ok INTEGER NOT NULL,
    status_code INTEGER,
    latency_ms REAL,
    error TEXT,
    checked_at TEXT NOT NULL
);
"""


class ResultStore:
    def __init__(self, db_path: str | Path = "health.db"):
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(SCHEMA)
        self.conn.commit()

    def record(self, result: CheckResult, checked_at: datetime | None = None) -> None:
        when = (checked_at or datetime.now(timezone.utc)).isoformat()
        self.conn.execute(
            "INSERT INTO checks (name, url, ok, status_code, latency_ms, error, checked_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (result.name, result.url, int(result.ok), result.status_code,
             result.latency_ms, result.error, when))
        self.conn.commit()

    def summary(self) -> list[dict]:
        """Per-endpoint uptime % and average latency over all recorded checks."""
        rows = self.conn.execute("""
            SELECT name, url, COUNT(*) AS checks,
                   SUM(ok) AS successes,
                   ROUND(100.0 * SUM(ok) / COUNT(*), 2) AS uptime_pct,
                   ROUND(AVG(latency_ms), 1) AS avg_latency_ms,
                   MAX(checked_at) AS last_checked
            FROM checks GROUP BY name, url ORDER BY name
        """).fetchall()
        return [dict(r) for r in rows]

    def export_csv(self, path: str | Path) -> int:
        rows = self.conn.execute("SELECT * FROM checks ORDER BY checked_at").fetchall()
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["id", "name", "url", "ok", "status_code",
                             "latency_ms", "error", "checked_at"])
            writer.writerows([tuple(r) for r in rows])
        return len(rows)

    def close(self) -> None:
        self.conn.close()
