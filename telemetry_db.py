import json
import sqlite3
import threading
import time


class TelemetryStore:
    def __init__(self, db_path="pulse_hud.db", max_rows=7200):
        self.db_path = db_path
        self.max_rows = max_rows
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._lock, self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS telemetry_samples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts_ms INTEGER NOT NULL,
                    cpu_pct REAL NOT NULL,
                    temp_c REAL,
                    mem_pct REAL NOT NULL,
                    disk_pct REAL NOT NULL,
                    rx_kbps REAL NOT NULL,
                    tx_kbps REAL NOT NULL,
                    payload_json TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_ts ON telemetry_samples(ts_ms)")

    def record(self, snap: dict):
        ts_ms = snap["timestamp"]
        cpu_pct = snap["cpu"]["total_percent"]
        temp_c = snap["cpu"]["temp_c"]
        mem_pct = snap["memory"]["percent"]
        disk_pct = snap["disk"]["percent"]
        rx_kbps = snap["network"]["rx_kbps"]
        tx_kbps = snap["network"]["tx_kbps"]
        payload_json = json.dumps(snap)

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO telemetry_samples
                (ts_ms, cpu_pct, temp_c, mem_pct, disk_pct, rx_kbps, tx_kbps, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ts_ms, cpu_pct, temp_c, mem_pct, disk_pct, rx_kbps, tx_kbps, payload_json),
            )
            # Keep DB bounded to max_rows (e.g., 7200 samples = 2 hours at 1Hz)
            conn.execute(
                """
                DELETE FROM telemetry_samples
                WHERE id NOT IN (
                    SELECT id FROM telemetry_samples ORDER BY id DESC LIMIT ?
                )
                """,
                (self.max_rows,),
            )

    def query_since(self, minutes=15, limit=300):
        cutoff_ms = int((time.time() - minutes * 60) * 1000)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT ts_ms, cpu_pct, temp_c, mem_pct, disk_pct, rx_kbps, tx_kbps
                FROM telemetry_samples
                WHERE ts_ms >= ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (cutoff_ms, limit),
            ).fetchall()
        return [dict(r) for r in reversed(rows)]