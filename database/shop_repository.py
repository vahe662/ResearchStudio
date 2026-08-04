import sqlite3
import json
from collections import Counter


class ShopRepository:
    """Read-only aggregate queries for shops represented by saved listings."""

    def __init__(self, database_path: str) -> None:
        self.database_path = database_path

    def get_all(self, search_text: str = "", limit: int | None = None) -> list[sqlite3.Row]:
        search_text = search_text.strip()
        where_clause = "WHERE TRIM(COALESCE(shop, '')) <> ''"
        parameters: list[str] = []

        if search_text:
            where_clause += " AND LOWER(shop) LIKE LOWER(?)"
            parameters.append(f"%{search_text}%")

        query = f"""
            SELECT
                MIN(TRIM(shop)) AS shop_name,
                COUNT(*) AS product_count,
                AVG(CASE WHEN price > 0 THEN price END) AS average_price,
                AVG(CASE WHEN rating > 0 THEN rating END) AS average_rating,
                COALESCE(SUM(CASE WHEN review_count > 0 THEN review_count ELSE 0 END), 0)
                    AS total_reviews,
                MIN(CASE WHEN price > 0 THEN price END) AS lowest_price,
                MAX(CASE WHEN price > 0 THEN price END) AS highest_price
            FROM listings
            {where_clause}
            GROUP BY LOWER(TRIM(shop))
            ORDER BY shop_name COLLATE NOCASE
        """

        if limit is not None:
            query += " LIMIT ?"
            parameters.append(int(limit))

        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row
            return connection.execute(query, parameters).fetchall()

    def get_details(self, shop_name):
        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute("""
                SELECT title, price, rating, review_count, ingredients
                FROM listings WHERE LOWER(TRIM(shop)) = LOWER(TRIM(?))
                ORDER BY review_count DESC, rating DESC
            """, (shop_name,)).fetchall()
        ingredients, keywords = Counter(), Counter()
        for row in rows:
            try: ingredients.update(json.loads(row["ingredients"] or "[]"))
            except json.JSONDecodeError: pass
            keywords.update(word.lower() for word in row["title"].split() if len(word) > 2)
        return {"listings": rows, "ingredients": ingredients.most_common(5), "keywords": keywords.most_common(5)}
