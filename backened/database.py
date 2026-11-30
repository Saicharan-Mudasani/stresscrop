"""Resilient database connection layer with MySQL primary and persistent SQLite fallback."""

from datetime import date, datetime
import os
import re
import sqlite3
import time
from typing import Any, Optional, Sequence, Tuple

from dotenv import load_dotenv
import mysql.connector

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SQL_DUMP_PATH = os.path.abspath(os.path.join(BASE_DIR, "..", "cropcare_db.sql"))
SQLITE_DB_PATH = os.path.join(BASE_DIR, "cropcare_local.db")

load_dotenv(os.path.join(BASE_DIR, ".env"))

_ACTIVE_BACKEND: str = "mysql"
_LAST_MYSQL_ERROR: Optional[str] = None
_SQLITE_INITIALIZED: bool = False
_MYSQL_RETRY_AFTER: float = 0.0


def get_db_backend() -> str:
    """Return the active database backend ('mysql' or 'sqlite')."""
    return _ACTIVE_BACKEND


def get_last_mysql_error() -> Optional[str]:
    """Return the last MySQL connection error if fallback occurred."""
    return _LAST_MYSQL_ERROR


def _adapt_sql_for_sqlite(query: str) -> str:
    """Translate MySQL-flavored SQL statements and placeholders for SQLite."""
    sql = query.replace("%s", "?")
    sql = re.sub(r"\bCURDATE\(\)", "DATE('now')", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\bNOW\(\)", "CURRENT_TIMESTAMP", sql, flags=re.IGNORECASE)

    if re.search(r"^\s*CREATE\s+TABLE\b", sql, flags=re.IGNORECASE):
        sql = re.sub(r"\bINT\s+NOT\s+NULL\s+AUTO_INCREMENT\b", "INTEGER PRIMARY KEY AUTOINCREMENT", sql, flags=re.IGNORECASE)
        sql = re.sub(r",\s*PRIMARY\s+KEY\s*\([^)]+\)", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bENGINE\s*=\s*\w+", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bDEFAULT\s+CHARSET\s*=\s*\w+", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bCOLLATE\s+\w+", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bCOLLATE\s*=\s*\w+", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bTINYINT\s*\(\s*1\s*\)", "INTEGER", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bDECIMAL\s*\(\s*\d+\s*,\s*\d+\s*\)", "REAL", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bAUTO_INCREMENT\s*=\s*\d+", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bKEY\s+`?[\w]+`?\s*\([^)]+\)\s*,?", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r",\s*\)", "\n)", sql)

    return sql


def _normalize_param(val: Any) -> Any:
    if isinstance(val, (date, datetime)):
        return val.isoformat()
    if isinstance(val, bool):
        return int(val)
    return val


class _SQLiteCompatCursor:
    """MySQL-connector compatible cursor wrapper around sqlite3.Cursor."""

    def __init__(self, conn: sqlite3.Connection, dictionary: bool = False):
        self._conn = conn
        self._cursor = conn.cursor()
        self._dictionary = dictionary
        self.lastrowid: Optional[int] = None
        self.rowcount: int = -1

    def execute(self, query: str, params: Optional[Sequence[Any]] = None) -> None:
        adapted = _adapt_sql_for_sqlite(query)
        bound: Tuple[Any, ...] = tuple(_normalize_param(p) for p in params) if params else ()
        self._cursor.execute(adapted, bound)
        self.lastrowid = self._cursor.lastrowid
        self.rowcount = self._cursor.rowcount

    def _convert_row(self, row: Any) -> Any:
        if row is None:
            return None
        if self._dictionary:
            cols = [desc[0] for desc in (self._cursor.description or [])]
            return dict(zip(cols, row))
        return tuple(row)

    def fetchone(self) -> Any:
        return self._convert_row(self._cursor.fetchone())

    def fetchall(self) -> list:
        rows = self._cursor.fetchall()
        if not self._dictionary:
            return [tuple(r) for r in rows]
        cols = [desc[0] for desc in (self._cursor.description or [])]
        return [dict(zip(cols, r)) for r in rows]

    def close(self) -> None:
        self._cursor.close()


class _SQLiteCompatConnection:
    """MySQL-connector compatible connection wrapper around sqlite3.Connection."""

    def __init__(self, db_path: str):
        self._conn = sqlite3.connect(db_path, check_same_thread=False, timeout=15.0)
        self._conn.execute("PRAGMA foreign_keys = ON;")
        self._connected = True

    def cursor(self, dictionary: bool = False) -> _SQLiteCompatCursor:
        return _SQLiteCompatCursor(self._conn, dictionary=dictionary)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def is_connected(self) -> bool:
        return self._connected

    def close(self) -> None:
        if self._connected:
            self._conn.close()
            self._connected = False


def _ensure_sqlite_seeded(db_path: str) -> None:
    """Create and seed the local SQLite database from cropcare_db.sql if empty."""
    global _SQLITE_INITIALIZED
    if _SQLITE_INITIALIZED and os.path.exists(db_path):
        return

    conn = sqlite3.connect(db_path, timeout=15.0)
    try:
        conn.execute("PRAGMA foreign_keys = OFF;")
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='farmers';")
        exists = cur.fetchone() is not None

        if not exists:
            cur.executescript("""
                CREATE TABLE IF NOT EXISTS states (
                    state_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    state_name TEXT NOT NULL UNIQUE
                );
                CREATE TABLE IF NOT EXISTS districts (
                    district_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    state_id INTEGER NOT NULL REFERENCES states(state_id) ON DELETE CASCADE,
                    district_name TEXT NOT NULL,
                    UNIQUE(state_id, district_name)
                );
                CREATE TABLE IF NOT EXISTS mandals (
                    mandal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    district_id INTEGER NOT NULL REFERENCES districts(district_id) ON DELETE CASCADE,
                    mandal_name TEXT NOT NULL,
                    UNIQUE(district_id, mandal_name)
                );
                CREATE TABLE IF NOT EXISTS villages (
                    village_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    mandal_id INTEGER NOT NULL REFERENCES mandals(mandal_id) ON DELETE CASCADE,
                    village_name TEXT NOT NULL,
                    UNIQUE(mandal_id, village_name)
                );
                CREATE TABLE IF NOT EXISTS farmers (
                    farmer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    farmer_name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    village_id INTEGER NOT NULL REFERENCES villages(village_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS fields (
                    field_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    farmer_id INTEGER NOT NULL REFERENCES farmers(farmer_id) ON DELETE CASCADE,
                    field_name TEXT NOT NULL,
                    area_acres REAL NOT NULL,
                    crop_type TEXT NOT NULL,
                    soil_type TEXT NOT NULL,
                    irrigation_method TEXT NOT NULL,
                    growth_stage TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS field_observations (
                    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    field_id INTEGER NOT NULL REFERENCES fields(field_id) ON DELETE CASCADE,
                    observation_date TEXT NOT NULL,
                    soil_moisture_m3_m3 REAL NOT NULL,
                    soil_temperature_c REAL NOT NULL,
                    air_temperature_c REAL NOT NULL,
                    relative_humidity_pct REAL NOT NULL,
                    rainfall_mm_day REAL NOT NULL,
                    et0_mm_day REAL NOT NULL,
                    actual_et_mm_day REAL NOT NULL,
                    ndvi REAL NOT NULL,
                    soil_ph REAL NOT NULL,
                    soil_organic_carbon_pct REAL NOT NULL,
                    nitrogen_kg_ha REAL NOT NULL,
                    phosphorus_kg_ha REAL NOT NULL,
                    potassium_kg_ha REAL NOT NULL,
                    electrical_conductivity_ds_m REAL NOT NULL,
                    irrigated_in_last_7_days INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS analysis_reports (
                    report_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    field_id INTEGER NOT NULL REFERENCES fields(field_id) ON DELETE CASCADE,
                    observation_id INTEGER NOT NULL REFERENCES field_observations(observation_id) ON DELETE CASCADE,
                    predicted_stress_risk TEXT NOT NULL,
                    predicted_stress_index REAL NOT NULL,
                    irrigation_priority_score REAL NOT NULL,
                    irrigation_priority_category TEXT NOT NULL,
                    analyzed_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
            """)

            if os.path.exists(SQL_DUMP_PATH):
                with open(SQL_DUMP_PATH, encoding="utf-8") as fh:
                    for line in fh:
                        stripped = line.strip()
                        if stripped.startswith("INSERT INTO "):
                            cur.execute(stripped)
            conn.commit()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS irrigation_decisions (
                decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
                field_id INTEGER NOT NULL REFERENCES fields(field_id) ON DELETE CASCADE,
                observation_id INTEGER NULL,
                recommended_water_m3 REAL NULL,
                decision_status TEXT NOT NULL,
                applied_water_m3 REAL NULL,
                officer_notes TEXT NULL,
                follow_up_date TEXT NULL,
                decided_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)
        cur.execute("PRAGMA table_info(irrigation_decisions)")
        cols = {r[1] for r in cur.fetchall()}
        if "follow_up_date" not in cols:
            cur.execute("ALTER TABLE irrigation_decisions ADD COLUMN follow_up_date TEXT NULL")
        conn.commit()
        _SQLITE_INITIALIZED = True
    finally:
        conn.close()


def ensure_decisions_table(connection: Any) -> None:
    """Ensure the Farmer-in-the-Loop irrigation_decisions table exists on the active DB."""
    cur = connection.cursor()
    try:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS irrigation_decisions (
                decision_id INT NOT NULL AUTO_INCREMENT,
                field_id INT NOT NULL,
                observation_id INT NULL,
                recommended_water_m3 DECIMAL(10,2) NULL,
                decision_status VARCHAR(40) NOT NULL,
                applied_water_m3 DECIMAL(10,2) NULL,
                officer_notes VARCHAR(500) NULL,
                follow_up_date DATE NULL,
                decided_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (decision_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        if get_db_backend() == "sqlite":
            cur.execute("PRAGMA table_info(irrigation_decisions)")
            cols = {r[1] for r in cur.fetchall()}
            if "follow_up_date" not in cols:
                cur.execute("ALTER TABLE irrigation_decisions ADD COLUMN follow_up_date TEXT NULL")
        connection.commit()
    finally:
        cur.close()


def get_connection():
    """Connect to MySQL if available, or fall back to persistent local SQLite."""
    global _ACTIVE_BACKEND, _LAST_MYSQL_ERROR, _MYSQL_RETRY_AFTER

    preferred = os.getenv("DB_BACKEND", "auto").strip().lower()
    now = time.monotonic()
    if preferred != "sqlite" and (preferred == "mysql" or now >= _MYSQL_RETRY_AFTER):
        try:
            connection = mysql.connector.connect(
                host=os.getenv("DB_HOST", "localhost"),
                port=int(os.getenv("DB_PORT", "3306")),
                user=os.getenv("DB_USER", "root"),
                password=os.getenv("DB_PASSWORD", ""),
                database=os.getenv("DB_NAME", "cropcare_db"),
                connection_timeout=2,
            )
            _ACTIVE_BACKEND = "mysql"
            _LAST_MYSQL_ERROR = None
            _MYSQL_RETRY_AFTER = 0.0
            return connection
        except Exception as exc:
            _LAST_MYSQL_ERROR = str(exc)
            _MYSQL_RETRY_AFTER = now + 60.0
            if preferred == "mysql":
                raise

    db_path = os.getenv("SQLITE_DB_PATH", SQLITE_DB_PATH)
    _ensure_sqlite_seeded(db_path)
    _ACTIVE_BACKEND = "sqlite"
    return _SQLiteCompatConnection(db_path)
