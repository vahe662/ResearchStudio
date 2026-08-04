import sqlite3

class SearchMixin:
    def _build_where_clause(self, search_text: str, fields: list[str]) -> tuple[str, list]:
        """Utility to build SQL WHERE clause for multiple fields."""
        if not search_text:
            return "", []
            
        terms = search_text.lower().split()
        clauses = []
        params = []
        
        for term in terms:
            term_clauses = []
            for field in fields:
                term_clauses.append(f"{field} LIKE ?")
                params.append(f"%{term}%")
            clauses.append(f"({' OR '.join(term_clauses)})")
            
        return " WHERE " + " AND ".join(clauses), params

    def search_for_context(self, search_text: str = "", limit: int = 50) -> list:
        """Fetch listings matching search text for AI context."""
        fields = ["title", "description", "category", "ingredients", "materials", "shop"]
        where_clause, params = self._build_where_clause(search_text, fields)
        
        cursor = self.connection.cursor()
        columns = "listing_id, title, description, shop, price, price_min, price_max, currency, rating, review_count, bestseller, etsy_pick, category, materials, ingredients, image_url, image_urls, listing_url, ships_from_country"
        query = f"SELECT {columns} FROM listings {where_clause} ORDER BY rating DESC, review_count DESC LIMIT ?"
        cursor.execute(query, params + [limit])
        return [self._row_to_listing(row) for row in cursor.fetchall()]

    def get_market_metrics(self, search_text: str = "") -> dict:
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            fields = ["title", "description", "category", "ingredients", "materials", "shop"]
            where_clause, params = self._build_where_clause(search_text, fields)
            
            cursor = self.connection.cursor()
            query = f"""
                SELECT 
                    COUNT(*) as listing_count,
                    COUNT(DISTINCT shop) as shop_count,
                    AVG(price) as average_price,
                    SUM(review_count) as total_reviews,
                    AVG(rating) as average_rating
                FROM listings {where_clause}
            """
            
            cursor.execute(query, params)
            row = cursor.fetchone()
            
            # If search returned 0, log a warning for investigation
            if (row["listing_count"] or 0) == 0:
                cursor.execute("SELECT COUNT(*) FROM listings")
                total_in_db = cursor.fetchone()[0]
                if total_in_db > 0:
                    logger.warning(f"Market metrics search for '{search_text}' returned 0 results, but DB has {total_in_db} listings.")
            
            return {
                "listing_count": row["listing_count"] or 0,
                "shop_count": row["shop_count"] or 0,
                "average_price": row["average_price"] or 0.0,
                "total_reviews": row["total_reviews"] or 0,
                "average_rating": row["average_rating"] or 0.0
            }
        except Exception as e:
            logger.error(f"Error in SearchMixin.get_market_metrics: {e}")
            raise

    def get_prices(self, search_text: str = "") -> list[float]:
        fields = ["title", "description", "category", "ingredients", "materials", "shop"]
        where_clause, params = self._build_where_clause(search_text, fields)
        cursor = self.connection.cursor()
        cursor.execute(f"SELECT price FROM listings {where_clause} {'AND' if where_clause else 'WHERE'} price > 0", params)
        return [r[0] for r in cursor.fetchall()]

    def get_structured_ingredients(self, search_text: str = "") -> list[dict]:
        fields = ["title", "description", "category", "ingredients", "materials", "shop"]
        where_clause, params = self._build_where_clause(search_text, fields)
        cursor = self.connection.cursor()
        cursor.execute(f"""
            SELECT li.listing_id, li.ingredient_name
            FROM listing_ingredients li
            JOIN listings l ON li.listing_id = l.listing_id
            {where_clause}
        """, params)
        return [{"listing_id": r[0], "ingredient_name": r[1]} for r in cursor.fetchall()]

    def get_pricing_data(self, search_text: str = "") -> list[dict]:
        fields = ["title", "description", "category", "ingredients", "materials", "shop"]
        where_clause, params = self._build_where_clause(search_text, fields)
        cursor = self.connection.cursor()
        cursor.execute(f"SELECT price, rating, review_count, title, category FROM listings {where_clause} {'AND' if where_clause else 'WHERE'} price > 0", params)
        return [{"price": r[0], "rating": r[1], "reviews": r[2], "title": r[3], "category": r[4]} for r in cursor.fetchall()]

    def get_ingredient_data(self, search_text: str = "") -> list[str]:
        fields = ["title", "description", "category", "ingredients", "materials", "shop"]
        where_clause, params = self._build_where_clause(search_text, fields)
        cursor = self.connection.cursor()
        cursor.execute(f"""
            SELECT DISTINCT ingredient_name 
            FROM listing_ingredients li
            JOIN listings l ON li.listing_id = l.listing_id
            {where_clause}
        """, params)
        return [r[0] for r in cursor.fetchall()]

    def get_trend_data(self, search_text: str = "") -> list[dict]:
        fields = ["title", "description", "category", "ingredients", "materials", "shop"]
        where_clause, params = self._build_where_clause(search_text, fields)
        cursor = self.connection.cursor()
        cursor.execute(f"""
            SELECT 
                strftime('%Y-%m', last_updated) as month,
                AVG(price) as avg_price,
                COUNT(*) as count,
                GROUP_CONCAT(title, '|') as titles,
                SUM(review_count) as total_reviews
            FROM listings {where_clause}
            GROUP BY month
            ORDER BY month ASC
        """, params)
        return [{"month": r[0], "avg_price": r[1], "count": r[2], "titles": (r[3] or "").split('|'), "review_count": r[4] or 0} for r in cursor.fetchall()]

    def get_ingredient_market_data(self, search_text: str = "") -> list[dict]:
        """Aggregate ingredient statistics for a given search."""
        fields = ["title", "description", "category", "ingredients", "materials", "shop"]
        where_clause, params = self._build_where_clause(search_text, fields)
        
        cursor = self.connection.cursor()
        cursor.execute(f"""
            SELECT 
                li.ingredient_name,
                COUNT(DISTINCT l.listing_id) as listing_count,
                SUM(l.review_count) as total_reviews,
                AVG(l.rating) as average_rating,
                AVG(l.price) as average_price,
                SUM(CASE WHEN l.bestseller = 1 THEN 1 ELSE 0 END) as bestseller_count,
                SUM(CASE WHEN l.etsy_pick = 1 THEN 1 ELSE 0 END) as etsy_pick_count,
                COUNT(DISTINCT l.shop) as shop_count
            FROM listing_ingredients li
            JOIN listings l ON li.listing_id = l.listing_id
            {where_clause}
            GROUP BY li.ingredient_name
            ORDER BY listing_count DESC
        """, params)
        
        return [
            {
                "name": r[0],
                "listing_count": r[1],
                "total_reviews": r[2] or 0,
                "average_rating": r[3] or 0.0,
                "average_price": r[4] or 0.0,
                "bestseller_count": r[5] or 0,
                "etsy_pick_count": r[6] or 0,
                "shop_count": r[7] or 0
            }
            for r in cursor.fetchall()
        ]
