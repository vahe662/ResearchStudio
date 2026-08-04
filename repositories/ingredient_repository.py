import sqlite3


class IngredientRepository:

    def __init__(self, database_path):

        self.database_path = database_path

    # --------------------------------------------------

    def connect(self):

        return sqlite3.connect(self.database_path)

    # --------------------------------------------------

    def get_all(self):

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""

            SELECT
                id,
                canonical_name,
                category

            FROM ingredients

            ORDER BY canonical_name

        """)

        rows = cursor.fetchall()

        conn.close()

        return rows

    # --------------------------------------------------

    def find_by_alias(self, alias):

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""

            SELECT
                i.id,
                i.canonical_name,
                i.category

            FROM ingredient_aliases a

            JOIN ingredients i

                ON a.ingredient_id = i.id

            WHERE lower(a.alias)=lower(?)

        """, (alias,))

        row = cursor.fetchone()

        conn.close()

        return row

    # --------------------------------------------------

    def add_ingredient(self,
                       canonical_name,
                       category):

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""

            INSERT INTO ingredients(

                canonical_name,
                category

            )

            VALUES (?, ?)

        """, (

            canonical_name,
            category

        ))

        ingredient_id = cursor.lastrowid

        conn.commit()

        conn.close()

        return ingredient_id
