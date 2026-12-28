# -*- coding: utf-8 -*-
"""
Kira Core Database Layer (Phase 1 — 2027 Modular Architecture)
Centralizes SQLite & PostgreSQL connectivity with automatic emergency
failover to local SQLite so /api/chat and core APIs stay healthy if the
external PostgreSQL database is temporarily unreachable.
"""

import os
import sqlite3
import threading
import time
from typing import Any, Callable, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.path.join(BASE_DIR, "chat_logs.db")

DATABASE_URL = os.environ.get("DATABASE_URL")
USE_POSTGRES = DATABASE_URL is not None

psycopg2 = None
if USE_POSTGRES:
    try:
        import psycopg2 as _psycopg2
        psycopg2 = _psycopg2
    except Exception:
        psycopg2 = None

_PG_FAILOVER_UNTIL = 0.0
_PG_FAILOVER_LAST_LOG = 0.0
_SQLITE_FALLBACK_ACTIVE = False
_SQLITE_FALLBACK_READY = False
_SQLITE_FALLBACK_LOCK = threading.Lock()
_DB_FALLBACK_TLS = threading.local()
_INIT_DB_CALLBACK: Optional[Callable[[], Any]] = None


def register_init_db_callback(fn: Callable[[], Any]) -> None:
    """Register app.init_db so SQLite fallback can lazily bootstrap tables."""
    global _INIT_DB_CALLBACK
    _INIT_DB_CALLBACK = fn


def should_use_postgres_now(use_postgres_override: Optional[bool] = None, failover_until_override: Optional[float] = None) -> bool:
    flag = USE_POSTGRES if use_postgres_override is None else bool(use_postgres_override)
    until = _PG_FAILOVER_UNTIL if failover_until_override is None else float(failover_until_override)
    return bool(flag and time.time() >= until)


def activate_pg_failover(err: Exception) -> None:
    global _PG_FAILOVER_UNTIL, _SQLITE_FALLBACK_ACTIVE, _PG_FAILOVER_LAST_LOG
    now = time.time()
    _PG_FAILOVER_UNTIL = now + 120.0
    _SQLITE_FALLBACK_ACTIVE = True
    if now - _PG_FAILOVER_LAST_LOG >= 60.0:
        _PG_FAILOVER_LAST_LOG = now
        print(f"⚠️ [DB Failover] PostgreSQL ไม่สามารถเชื่อมต่อได้ ({type(err).__name__}: {str(err)[:120]}) → สลับไปใช้ SQLite สำรอง 120 วินาที")


def ensure_sqlite_fallback_tables() -> None:
    global _SQLITE_FALLBACK_READY
    if _SQLITE_FALLBACK_READY or getattr(_DB_FALLBACK_TLS, "initializing", False):
        return
    if _INIT_DB_CALLBACK is None:
        return
    with _SQLITE_FALLBACK_LOCK:
        if _SQLITE_FALLBACK_READY:
            return
        _DB_FALLBACK_TLS.initializing = True
        try:
            _SQLITE_FALLBACK_READY = True
            _INIT_DB_CALLBACK()
        except Exception as ie:
            _SQLITE_FALLBACK_READY = False
            print(f"⚠️ [DB Failover] สร้างตาราง SQLite สำรองไม่สมบูรณ์: {ie}")
        finally:
            _DB_FALLBACK_TLS.initializing = False


def get_db_connection(
    force_sqlite: bool = False,
    *,
    use_postgres_override: Optional[bool] = None,
    psycopg2_override: Any = None,
    failover_until_override: Optional[float] = None,
    db_url_override: Optional[str] = None,
    db_file_override: Optional[str] = None,
):
    global _SQLITE_FALLBACK_ACTIVE
    pg_mod = psycopg2 if psycopg2_override is None else psycopg2_override
    db_url = DATABASE_URL if db_url_override is None else db_url_override
    db_path = DB_FILE if db_file_override is None else db_file_override

    if not force_sqlite and should_use_postgres_now(use_postgres_override, failover_until_override) and pg_mod is not None:
        try:
            conn = pg_mod.connect(db_url, connect_timeout=5)
            _SQLITE_FALLBACK_ACTIVE = False
            return conn
        except Exception as pg_err:
            activate_pg_failover(pg_err)
    return sqlite3.connect(db_path, timeout=30.0)


def execute_query(
    sql: str,
    params=(),
    fetch=None,
    _force_sqlite: bool = False,
    *,
    use_postgres_override: Optional[bool] = None,
    psycopg2_override: Any = None,
    failover_until_override: Optional[float] = None,
    db_url_override: Optional[str] = None,
    db_file_override: Optional[str] = None,
):
    global _SQLITE_FALLBACK_ACTIVE
    pg_flag = USE_POSTGRES if use_postgres_override is None else bool(use_postgres_override)
    pg_mod = psycopg2 if psycopg2_override is None else psycopg2_override
    db_url = DATABASE_URL if db_url_override is None else db_url_override
    db_path = DB_FILE if db_file_override is None else db_file_override

    use_pg = (not _force_sqlite) and should_use_postgres_now(pg_flag, failover_until_override) and pg_mod is not None
    conn = None
    if use_pg:
        try:
            conn = pg_mod.connect(db_url, connect_timeout=5)
            _SQLITE_FALLBACK_ACTIVE = False
        except Exception as pg_err:
            activate_pg_failover(pg_err)
            use_pg = False

    if not use_pg:
        if pg_flag and not getattr(_DB_FALLBACK_TLS, "initializing", False):
            ensure_sqlite_fallback_tables()
        conn = sqlite3.connect(db_path, timeout=30.0)

    exec_sql = sql
    if use_pg:
        exec_sql = exec_sql.replace("?", "%s")
        exec_sql = exec_sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")

    try:
        c = conn.cursor()
        c.execute(exec_sql, params)
        if fetch == "all":
            return c.fetchall()
        elif fetch == "one":
            return c.fetchone()
        else:
            conn.commit()
            return None
    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        raise e
    finally:
        try:
            conn.close()
        except Exception:
            pass


def get_db_health_label(db_ok: bool, use_postgres_override: Optional[bool] = None) -> str:
    if not db_ok:
        return "disconnected"
    pg_flag = USE_POSTGRES if use_postgres_override is None else bool(use_postgres_override)
    return "connected (sqlite-fallback)" if (pg_flag and _SQLITE_FALLBACK_ACTIVE) else "connected"
