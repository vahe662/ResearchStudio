import sqlite3

class IngredientMixin:
    def get_ingredient_explorer_list(self) -> list:
        """Fetch alphabetical list of ingredients with product counts."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT ingredient_name, COUNT(*) as count
            FROM listing_ingredients
            GROUP BY ingredient_name
            ORDER BY ingredient_name ASC
        """)
        return [{"name": r[0], "count": r[1]} for r in cursor.fetchall()]

    def get_ingredient_details(self, ingredient_name: str) -> dict:
        cursor = self.connection.cursor()
        
        # General Stats
        cursor.execute("SELECT COUNT(*) FROM listings")
        total_listings = cursor.fetchone()[0] or 1
        
        cursor.execute("""
            SELECT 
                COUNT(*) as count,
                AVG(l.price) as avg_price,
                AVG(l.rating) as avg_rating,
                AVG(l.review_count) as avg_reviews
            FROM listing_ingredients li
            JOIN listings l ON li.listing_id = l.listing_id
            WHERE li.ingredient_name = ?
        """, (ingredient_name,))
        stats = cursor.fetchone()
        
        return {
            "name": ingredient_name,
            "count": stats["count"],
            "percentage": (stats["count"] / total_listings) * 100,
            "avg_price": stats["avg_price"] or 0,
            "avg_rating": stats["avg_rating"] or 0,
            "avg_reviews": stats["avg_reviews"] or 0
        }

    def get_ingredient_pairings(self, ingredient_name: str, limit=20) -> list:
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT ingredient_b, occurrence_count
            FROM ingredient_cooccurrence
            WHERE ingredient_a = ?
            ORDER BY occurrence_count DESC
            LIMIT ?
        """, (ingredient_name, limit))
        
        results = []
        rows = cursor.fetchall()
        
        # Get total for percentage
        total = sum(r[1] for r in rows) or 1
        
        for r in rows:
            results.append({
                "name": r[0],
                "count": r[1],
                "percentage": (r[1] / total) * 100
            })
        return results

    def get_ingredient_shops(self, ingredient_name: str) -> list:
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT 
                l.shop,
                COUNT(*) as count,
                AVG(l.rating) as avg_rating
            FROM listing_ingredients li
            JOIN listings l ON li.listing_id = l.listing_id
            WHERE li.ingredient_name = ? AND l.shop != ''
            GROUP BY l.shop
            ORDER BY count DESC
            LIMIT 10
        """, (ingredient_name,))
        
        results = []
        for r in cursor.fetchall():
            results.append({
                "shop": r[0],
                "count": r[1],
                "rating": r[2] or 0
            })
        return results

    def get_ingredient_products(self, ingredient_name: str) -> list:
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT 
                l.title,
                l.shop,
                l.price,
                l.rating,
                l.review_count,
                l.listing_url
            FROM listing_ingredients li
            JOIN listings l ON li.listing_id = l.listing_id
            WHERE li.ingredient_name = ?
            ORDER BY l.rating DESC, l.review_count DESC
            LIMIT 50
        """, (ingredient_name,))
        
        results = []
        for r in cursor.fetchall():
            results.append({
                "title": r[0],
                "shop": r[1],
                "price": r[2],
                "rating": r[3],
                "reviews": r[4],
                "url": r[5]
            })
        return results

    def get_cooccurrences(self, ingredient_name: str = None) -> list[tuple]:
        cursor = self.connection.cursor()
        if ingredient_name:
            cursor.execute("""
                SELECT ingredient_a, ingredient_b, occurrence_count
                FROM ingredient_cooccurrence
                WHERE ingredient_a = ? OR ingredient_b = ?
                ORDER BY occurrence_count DESC
            """, (ingredient_name, ingredient_name))
        else:
            cursor.execute("""
                SELECT ingredient_a, ingredient_b, occurrence_count
                FROM ingredient_cooccurrence
                ORDER BY occurrence_count DESC
            """)
        return cursor.fetchall()
