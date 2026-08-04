import sqlite3
import json
import os
import logging
import time

class LoggedCursor(sqlite3.Cursor):
    def execute(self, sql, parameters=()):
        from ui.instrumentation import Instrumentation
        start = time.perf_counter()
        try:
            return super().execute(sql, parameters)
        finally:
            duration = (time.perf_counter() - start) * 1000
            Instrumentation.log_sql(sql, duration)

class ConnectionWrapper:
    def __init__(self, conn):
        self._conn = conn
    def cursor(self, *args, **kwargs):
        return self._conn.cursor(factory=LoggedCursor)
    def __getattr__(self, name):
        return getattr(self._conn, name)
    def execute(self, *args, **kwargs):
        # Also wrap direct connection.execute
        from ui.instrumentation import Instrumentation
        start = time.perf_counter()
        try:
            return self._conn.execute(*args, **kwargs)
        finally:
            duration = (time.perf_counter() - start) * 1000
            Instrumentation.log_sql(args[0] if args else "Direct Execute", duration)
    def commit(self): return self._conn.commit()
    def close(self): return self._conn.close()

class BaseRepository:
    def __init__(self, database_path: str) -> None:
        self.database_path = database_path
        conn = sqlite3.connect(database_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        self.connection = ConnectionWrapper(conn)
        
        # Enable SQLite foreign key support
        self.connection.execute("PRAGMA foreign_keys = ON")
        
        # Performance tuning
        self.connection.execute("PRAGMA journal_mode = WAL")
        self.connection.execute("PRAGMA synchronous = NORMAL")
        self.connection.execute("PRAGMA busy_timeout = 30000") # 30 seconds

    @staticmethod
    def _to_json(value: list | dict | None) -> str:
        if value is None:
            return "[]"
        return json.dumps(value)

    @staticmethod
    def _from_json(value: str | None) -> list | dict:
        if not value:
            return []
        try:
            return json.loads(value)
        except Exception:
            return []

    def close(self) -> None:
        if self.connection:
            self.connection.close()
