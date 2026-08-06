import json
import logging
import traceback
from collections import Counter

from database.database import connect

LOGGER = logging.getLogger(__name__)


class IngredientRepository:
    def get_count(self) -> int:
        """Return total number of ingredients in the master database."""
        conn = connect()
        try:
            cursor = conn.execute("SELECT COUNT(*) FROM ingredients")
            return cursor.fetchone()[0]
        finally:
            conn.close()

    def is_known(self, text):
        if not text:
            return False

        if self.find_by_name(text):
            return True

        if self.find_by_alias(text):
            return True

        return False

    def add_category(self, name, description=None):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            INSERT OR IGNORE INTO ingredient_categories(name, description)
            VALUES (?, ?)
        """, (name, description))

        conn.commit()
        conn.close()

    def get_categories(self):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            SELECT id, name
            FROM ingredient_categories
            ORDER BY name
        """)

        rows = cur.fetchall()
        conn.close()
        return rows

    def get_category(self, name):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            SELECT id, name
            FROM ingredient_categories
            WHERE name = ?
        """, (name,))

        row = cur.fetchone()
        conn.close()
        return row

    def add_ingredient(
        self,
        name,
        category_id=None,
        inci_name=None,
        common_name=None,
        sap_bar=None,
        koh_value=None,
        origin=None,
        extraction_method=None,
        part_of_plant=None,
        melting_point=None,
        oil_color=None,
        scent=None,
        shelf_life=None,
        shelf_life_details=None,
        usage_instructions=None,
        description=None
    ):
        conn = connect()
        cur = conn.cursor()

        print("Rows changed:", conn.total_changes)
        print("Last row id:", cur.lastrowid)



        # SQL intentionally left unchanged for now.
        cur.execute("""
            INSERT OR IGNORE INTO ingredients (
                name,
                inci_name,
                common_name,
                category_id,
                sap_bar,
                koh_value,
                origin,
                extraction_method,
                part_of_plant,
                melting_point,
                oil_color,
                scent,
                shelf_life,
                shelf_life_details,
                usage_instructions,
                description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            name,
            inci_name,
            common_name,
            category_id,
            sap_bar,
            koh_value,
            origin,
            extraction_method,
            part_of_plant,
            melting_point,
            oil_color,
            scent,
            shelf_life,
            shelf_life_details,
            usage_instructions,
            description
        ))


        conn.commit()
        conn.close()

    def find_by_name(self, name):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            SELECT id, name, inci_name, category_id, description
            FROM ingredients
            WHERE LOWER(name)=LOWER(?)
        """, (name,))

        row = cur.fetchone()
        conn.close()
        return row

    def get_all(self, search_text="", category_id=None, limit=None):
        try:
            LOGGER.info(f"START get_all(search={search_text!r}, cat={category_id!r}, limit={limit!r})")
            conn = connect()
            cur = conn.cursor()

            conditions = []
            parameters = []

            if search_text:
                conditions.append("""(
                    LOWER(an.name) LIKE LOWER(?)
                    OR LOWER(COALESCE(i.inci_name, '')) LIKE LOWER(?)
                    OR LOWER(COALESCE(i.common_name, '')) LIKE LOWER(?)
                )""")
                like = f"%{search_text.strip()}%"
                parameters.extend([like, like, like])

            if category_id is not None:
                conditions.append("i.category_id = ?")
                parameters.append(category_id)

            where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""

            limit_clause = ""
            if limit is not None:
                limit_clause = " LIMIT ?"
                parameters.append(int(limit))

            LOGGER.info("Executing get_all SQL (UNION with listing_ingredients)")
            cur.execute(f"""
                WITH all_names AS (
                    SELECT name FROM ingredients
                    UNION
                    SELECT DISTINCT ingredient_name FROM listing_ingredients
                )
                SELECT
                    i.id, an.name, i.inci_name, i.common_name, i.category_id,
                    COALESCE(c.name, 'Uncategorized') AS category_name,
                    (SELECT COUNT(*) FROM ingredient_aliases WHERE ingredient_id = i.id) AS alias_count,
                    (SELECT COUNT(*) FROM supplier_products WHERE ingredient_id = i.id) AS supplier_product_count
                FROM all_names an
                LEFT JOIN ingredients i ON i.name = an.name
                LEFT JOIN ingredient_categories c ON c.id = i.category_id
                {where_clause}
                ORDER BY an.name COLLATE NOCASE
                {limit_clause}
            """, parameters)

            rows = cur.fetchall()
            conn.close()
            LOGGER.info(f"END get_all: {len(rows)} rows returned")
            return rows
        except Exception:
            LOGGER.error(f"EXCEPTION in get_all:\n{traceback.format_exc()}")
            raise

    def add_alias(self, ingredient_id, alias):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            INSERT OR IGNORE INTO ingredient_aliases
            (ingredient_id, alias)
            VALUES (?, ?)
        """, (ingredient_id, alias))

        conn.commit()
        conn.close()

    def find_by_alias(self, alias):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            SELECT i.id, i.name, i.inci_name, i.category_id
            FROM ingredient_aliases a
            JOIN ingredients i
                ON a.ingredient_id=i.id
            WHERE LOWER(a.alias)=LOWER(?)
        """, (alias,))

        row = cur.fetchone()
        conn.close()
        return row

    def queue_unknown(self, name):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            INSERT INTO unknown_ingredients
            (name, times_seen)
            VALUES (?,1)
            ON CONFLICT(name)
            DO UPDATE SET
                times_seen=times_seen+1,
                last_seen=CURRENT_TIMESTAMP
        """, (name,))

        conn.commit()
        conn.close()

    def get_unknowns(self, status="pending"):
        try:
            LOGGER.info(f"START get_unknowns(status={status!r})")
            conn = connect()
            cur = conn.cursor()

            LOGGER.info("Executing get_unknowns SQL")
            cur.execute("""
                SELECT id, name, times_seen, status
                FROM unknown_ingredients
                WHERE status = ?
                ORDER BY times_seen DESC, name COLLATE NOCASE
            """, (status,))

            rows = cur.fetchall()
            conn.close()
            LOGGER.info(f"END get_unknowns: {len(rows)} rows returned")
            return rows
        except Exception:
            LOGGER.error(f"EXCEPTION in get_unknowns:\n{traceback.format_exc()}")
            raise

    def update_unknown_status(self, unknown_id, status):
        conn = connect()
        cur = conn.cursor()

        cur.execute("""
            UPDATE unknown_ingredients
            SET status = ?
            WHERE id = ?
        """, (status, unknown_id))

        conn.commit()
        conn.close()

    def get_intelligence(self, ingredient_name):
        try:
            LOGGER.info(f"START get_intelligence(name={ingredient_name!r})")
            conn = connect()
            cur = conn.cursor()
            
            LOGGER.info("Executing get_intelligence SQL (optimized join on listing_ingredients)")
            cur.execute("""
                SELECT l.title, l.shop, l.price, l.rating, l.ingredients
                FROM listings l
                JOIN listing_ingredients li ON l.listing_id = li.listing_id
                WHERE LOWER(li.ingredient_name) = LOWER(?)
            """, (ingredient_name,))
            rows = cur.fetchall()
            conn.close()
            
            LOGGER.info(f"Processing {len(rows)} rows for intelligence")
            prices = [row[2] for row in rows if row[2] and row[2] > 0]
            ratings = [row[3] for row in rows if row[3] and row[3] > 0]
            partners, keywords = Counter(), Counter()
            
            for i, row in enumerate(rows):
                if i % 100 == 0 and i > 0:
                    LOGGER.info(f"Processing row {i}/{len(rows)}")
                try:
                    partners.update(value for value in json.loads(row[4] or "[]") if value.lower() != ingredient_name.lower())
                except (json.JSONDecodeError, TypeError):
                    pass
                keywords.update(word.lower() for word in row[0].split() if len(word) > 2)
            
            result = {"listings": len(rows), "shops": len({row[1] for row in rows if row[1]}),
                    "average_price": sum(prices) / len(prices) if prices else None,
                    "average_rating": sum(ratings) / len(ratings) if ratings else None,
                    "partners": partners.most_common(5), "keywords": keywords.most_common(5)}
            LOGGER.info("END get_intelligence")
            return result
        except Exception:
            LOGGER.error(f"EXCEPTION in get_intelligence:\n{traceback.format_exc()}")
            raise
