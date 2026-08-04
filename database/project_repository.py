import re
import sqlite3


class ProjectRepository:
    """Persistence for locally managed research projects."""

    def __init__(self, database_path: str) -> None:
        self.database_path = database_path

    def get_all(self) -> list[sqlite3.Row]:
        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row
            return connection.execute("""
                SELECT id, name, description, status, created_at, updated_at
                FROM projects
                ORDER BY updated_at DESC, name COLLATE NOCASE
            """).fetchall()

    def search(self, search_text: str = "", limit: int = 20) -> list[sqlite3.Row]:
        """Return a limited set of projects relevant to a local question."""
        search_terms = re.findall(r"[a-z0-9]+", (search_text or "").casefold())[:8]
        conditions = []
        parameters = []

        for term in search_terms:
            like = f"%{term}%"
            conditions.append("""
                (
                    LOWER(COALESCE(name, '')) LIKE ?
                    OR LOWER(COALESCE(description, '')) LIKE ?
                    OR LOWER(COALESCE(status, '')) LIKE ?
                )
            """)
            parameters.extend([like] * 3)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        parameters.append(int(limit))
        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row
            return connection.execute(f"""
                SELECT id, name, description, status, created_at, updated_at
                FROM projects
                {where_clause}
                ORDER BY updated_at DESC, name COLLATE NOCASE
                LIMIT ?
            """, parameters).fetchall()

    def create(self, name: str, description: str, status: str) -> None:
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("""
                INSERT INTO projects (name, description, status)
                VALUES (?, ?, ?)
            """, (name.strip(), description.strip(), status))

    def update(self, project_id: int, name: str, description: str, status: str) -> None:
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("""
                UPDATE projects
                SET name = ?, description = ?, status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (name.strip(), description.strip(), status, project_id))

    def delete(self, project_id: int) -> None:
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))
