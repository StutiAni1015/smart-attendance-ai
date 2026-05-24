"""
Database abstraction layer.
Supports MySQL (production) and SQLite (development/demo, USE_SQLITE=true).
"""
import os
import logging
from flask import current_app, g

logger = logging.getLogger(__name__)

USE_SQLITE = os.getenv('USE_SQLITE', 'false').lower() == 'true'


# ============================================================
# SQLite helpers
# ============================================================

def _sqlite_path():
    return os.path.join(os.path.dirname(__file__), '..', 'smart_attendance.db')


def _dict_factory(cursor, row):
    """Return sqlite3 rows as dicts (mirrors pymysql DictCursor)."""
    return {col[0]: row[i] for i, col in enumerate(cursor.description)}


def _sqlite_connect():
    import sqlite3
    path = _sqlite_path()
    conn = sqlite3.connect(path, check_same_thread=False,
                           detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
    conn.row_factory = _dict_factory
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# ============================================================
# MySQL helpers
# ============================================================

def _mysql_connect():
    import pymysql
    import pymysql.cursors
    return pymysql.connect(
        host=current_app.config['DB_HOST'],
        port=current_app.config['DB_PORT'],
        user=current_app.config['DB_USER'],
        password=current_app.config['DB_PASSWORD'],
        database=current_app.config['DB_NAME'],
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


# ============================================================
# Public API — same interface for both backends
# ============================================================

def get_db():
    if 'db' not in g:
        try:
            if USE_SQLITE:
                g.db = _sqlite_connect()
                g.db_type = 'sqlite'
            else:
                g.db = _mysql_connect()
                g.db_type = 'mysql'
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            raise
    return g.db


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def _sqlite_compat(sql):
    """Translate MySQL-flavoured SQL to SQLite."""
    import re
    sql = sql.replace('%s', '?')
    sql = re.sub(r'\bTRUE\b',  '1', sql, flags=re.IGNORECASE)
    sql = re.sub(r'\bFALSE\b', '0', sql, flags=re.IGNORECASE)
    sql = re.sub(r'\bNOW\(\)',     "datetime('now')", sql, flags=re.IGNORECASE)
    sql = re.sub(r'\bCURDATE\(\)', "date('now')",     sql, flags=re.IGNORECASE)
    sql = re.sub(r'\bCURTIME\(\)', "time('now')",     sql, flags=re.IGNORECASE)
    # YEAR(col) → strftime('%Y', col) as integer
    sql = re.sub(r'\bYEAR\(([^)]+)\)',
                 lambda m: f"CAST(strftime('%Y', {m.group(1)}) AS INTEGER)", sql, flags=re.IGNORECASE)
    # MONTH(col) → integer month
    sql = re.sub(r'\bMONTH\(([^)]+)\)',
                 lambda m: f"CAST(strftime('%m', {m.group(1)}) AS INTEGER)", sql, flags=re.IGNORECASE)
    # MONTHNAME(col) → month abbreviation via strftime
    sql = re.sub(r'\bMONTHNAME\(([^)]+)\)',
                 lambda m: f"strftime('%B', {m.group(1)})", sql, flags=re.IGNORECASE)
    # TIME_FORMAT(col, fmt) → just return the time column
    sql = re.sub(r"\bTIME_FORMAT\(([^,]+),\s*'[^']+'\)", r'\1', sql, flags=re.IGNORECASE)
    # <=> (null-safe equal) → IS
    sql = sql.replace('<=>', 'IS')
    # LONGBLOB / BLOB differences — no-op for queries
    return sql


def query_db(sql, args=(), one=False, commit=False):
    db = get_db()
    if getattr(g, 'db_type', '') == 'sqlite':
        sql = _sqlite_compat(sql)
    try:
        if getattr(g, 'db_type', '') == 'sqlite':
            cur = db.execute(sql, args)
            if commit:
                db.commit()
                return cur.lastrowid or cur.rowcount
            rv = cur.fetchall()
        else:
            with db.cursor() as cursor:
                cursor.execute(sql, args)
                if commit:
                    db.commit()
                    return cursor.lastrowid if cursor.lastrowid else cursor.rowcount
                rv = cursor.fetchall()
        return (rv[0] if rv else None) if one else rv
    except Exception as e:
        if commit and getattr(g, 'db_type', '') != 'sqlite':
            db.rollback()
        logger.error(f"Query failed: {e} | SQL: {sql[:120]}")
        raise


def execute_db(sql, args=(), many=False):
    db = get_db()
    if getattr(g, 'db_type', '') == 'sqlite':
        sql = _sqlite_compat(sql)
    try:
        if getattr(g, 'db_type', '') == 'sqlite':
            if many:
                db.executemany(sql, args)
            else:
                cur = db.execute(sql, args)
            db.commit()
            return cur.lastrowid if not many else 0
        else:
            import pymysql
            with db.cursor() as cursor:
                if many:
                    cursor.executemany(sql, args)
                else:
                    cursor.execute(sql, args)
                db.commit()
                return cursor.lastrowid if cursor.lastrowid else cursor.rowcount
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        logger.error(f"Execute failed: {e} | SQL: {sql[:120]}")
        raise


def init_db_connection(app):
    app.teardown_appcontext(close_db)
