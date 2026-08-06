import sqlite3
import time

from performance_tracker import TRACKER


class BlacklistRepository:
    VALID_TYPES = {"listing", "shop", "keyword", "category"}

    def __init__(self, database_path):
        self.database_path = database_path
        self._cache = None
        self._cache_time = 0
        self._cache_ttl = 60 # 60 seconds cache

    def add(self, rule_type, value):
        if rule_type not in self.VALID_TYPES or not value or not value.strip():
            return
        TRACKER.increment_count("sqlite_commits")
        with sqlite3.connect(self.database_path) as connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO blacklist_rules(rule_type, value) VALUES (?, ?)",
                (rule_type, value.strip()),
            )
            self._cache = None # Invalidate cache
            if cursor.lastrowid:
                return cursor.lastrowid
            row = connection.execute("SELECT id FROM blacklist_rules WHERE rule_type = ? AND LOWER(value) = LOWER(?)", (rule_type, value.strip())).fetchone()
            return row[0] if row else None

    def get_all(self):
        TRACKER.increment_count("sqlite_selects")
        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row
            return connection.execute("""
                SELECT id, rule_type, value, created_at
                FROM blacklist_rules
                ORDER BY created_at DESC, id DESC
            """).fetchall()

    def delete(self, rule_id):
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("DELETE FROM blacklist_rules WHERE id = ?", (rule_id,))
            self._cache = None # Invalidate cache

    def rules_by_type(self):
        now = time.time()
        if self._cache and (now - self._cache_time) < self._cache_ttl:
            return self._cache

        result = {rule_type: set() for rule_type in self.VALID_TYPES}
        for row in self.get_all():
            result[row["rule_type"]].add(row["value"].lower())
        
        self._cache = result
        self._cache_time = now
        return result
