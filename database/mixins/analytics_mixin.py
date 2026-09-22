import os


class AnalyticsMixin:
    def get_market_summary(self) -> dict:
        """Fetch summary statistics for the analytics dashboard."""
        cursor = self.connection.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM listings")
        total_listings = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(DISTINCT shop) FROM listings")
        total_shops = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT 
                AVG(price) as avg_price,
                AVG(rating) as avg_rating,
                SUM(review_count) as total_reviews
            FROM listings
            WHERE price > 0
        """)
        market_row = cursor.fetchone()
        
        return {
            "products": total_listings,
            "shops": total_shops,
            "average_price": market_row["avg_price"],
            "average_rating": market_row["avg_rating"],
            "total_reviews": market_row["total_reviews"] or 0
        }

    def get_price_distribution_data(self):
        """Fetch all non-zero prices for distribution analysis."""
        cursor = self.connection.cursor()
        cursor.execute("SELECT price FROM listings WHERE price > 0 ORDER BY price")
        return [row[0] for row in cursor.fetchall()]

    def get_shop_averages_data(self, limit=10):
        """Fetch average price per shop."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT shop, AVG(price) as avg_price
            FROM listings
            WHERE shop IS NOT NULL AND shop != '' AND price > 0
            GROUP BY shop
            ORDER BY avg_price DESC
            LIMIT ?
        """, (limit,))
        return cursor.fetchall()

    def get_listing_texts(self):
        """Fetch titles and descriptions for keyword analysis."""
        cursor = self.connection.cursor()
        cursor.execute("SELECT title, description FROM listings")
        return cursor.fetchall()

    def get_keyword_stats(self, phrase):
        """Fetch stats for a specific keyword phrase using unified search rules."""
        if not hasattr(self, '_build_where_clause'):
             # Fallback if SearchMixin is not present (should not happen in ListingRepository)
             cursor = self.connection.cursor()
             cursor.execute("""
                 SELECT price, rating, review_count, title
                 FROM listings
                 WHERE LOWER(title) LIKE LOWER(?)
             """, (f"%{phrase}%",))
             return cursor.fetchall()
             
        fields = ["title", "description", "category", "ingredients", "materials", "shop"]
        where_clause, params = self._build_where_clause(phrase, fields)
        
        cursor = self.connection.cursor()
        cursor.execute(f"""
            SELECT price, rating, review_count, title
            FROM listings
            {where_clause}
        """, params)
        return cursor.fetchall()

    def get_market_intelligence_stats(self) -> dict:
        """Fetch general statistics for the market intelligence dashboard."""
        cursor = self.connection.cursor()
        
        # Database Stats
        cursor.execute("SELECT COUNT(*) FROM listings")
        total_listings = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(DISTINCT shop) FROM listings")
        total_shops = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(DISTINCT ingredient_name) FROM listing_ingredients")
        total_ingredients = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM suppliers")
        total_suppliers = cursor.fetchone()[0]
        
        # Market Stats
        cursor.execute("""
            SELECT 
                AVG(price) as avg_price,
                AVG(rating) as avg_rating,
                SUM(review_count) as total_reviews,
                MIN(price) as min_price,
                MAX(price) as max_price
            FROM listings
            WHERE price > 0
        """)
        market_row = cursor.fetchone()
        
        # Median Price (approximate or via sorted list)
        cursor.execute("SELECT price FROM listings WHERE price > 0 ORDER BY price")
        prices = [r[0] for r in cursor.fetchall()]
        median_price = prices[len(prices)//2] if prices else 0
        
        # Scraper Health
        cursor.execute("SELECT MAX(last_updated), COUNT(*) FROM listings")
        last_crawl_row = cursor.fetchone()
        
        return {
            "database": {
                "total_listings": total_listings,
                "total_shops": total_shops,
                "total_ingredients": total_ingredients,
                "total_suppliers": total_suppliers
            },
            "market": {
                "avg_price": market_row["avg_price"] or 0,
                "median_price": median_price,
                "max_price": market_row["max_price"] or 0,
                "min_price": market_row["min_price"] or 0,
                "avg_rating": market_row["avg_rating"] or 0,
                "avg_reviews": (market_row["total_reviews"] / total_listings) if total_listings > 0 else 0
            },
            "health": {
                "last_crawl": last_crawl_row[0] or "Never",
                "total_crawls": 0, # To be implemented if we track crawl sessions
                "success": total_listings,
                "failed": 0,
                "db_size": f"{os.path.getsize(self.database_path) / (1024*1024):.2f} MB" if hasattr(self, 'database_path') else "Unknown"
            }
        }

    def get_top_ingredients_stats(self, limit=10) -> list:
        cursor = self.connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM listings")
        total = cursor.fetchone()[0] or 1
        
        cursor.execute("""
            SELECT ingredient_name, COUNT(*) as count
            FROM listing_ingredients
            GROUP BY ingredient_name
            ORDER BY count DESC
            LIMIT ?
        """, (limit,))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "name": row["ingredient_name"],
                "count": row["count"],
                "percentage": (row["count"] / total) * 100
            })
        return results

    def get_top_shops_stats(self, limit=10) -> list:
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT shop, COUNT(*) as count, AVG(rating) as avg_rating
            FROM listings
            WHERE shop IS NOT NULL AND shop != ''
            GROUP BY shop
            ORDER BY count DESC
            LIMIT ?
        """, (limit,))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "name": row["shop"],
                "count": row["count"],
                "rating": row["avg_rating"] or 0
            })
        return results

    def get_raw_category_metrics(self, limit=10) -> list:
        """Fetch raw category statistics for opportunity analysis."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT 
                category,
                COUNT(*) as competition,
                AVG(price) as avg_price,
                AVG(rating) as avg_rating,
                AVG(review_count) as avg_reviews
            FROM listings
            WHERE category IS NOT NULL AND category != ''
            GROUP BY category
            HAVING competition > 2
            ORDER BY (AVG(price) * AVG(rating) * (SUM(review_count) + 1)) / (COUNT(*) + 1) DESC
            LIMIT ?
        """, (limit,))
        return cursor.fetchall()

    def get_raw_ingredient_opportunities(self, limit=10) -> list:
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT 
                li.ingredient_name,
                COUNT(l.listing_id) as competition,
                AVG(l.price) as avg_price,
                AVG(l.rating) as avg_rating,
                SUM(CASE WHEN l.bestseller = 1 OR l.etsy_pick = 1 THEN 1 ELSE 0 END) as trending_score
            FROM listing_ingredients li
            JOIN listings l ON li.listing_id = l.listing_id
            GROUP BY li.ingredient_name
            HAVING competition >= 2
            ORDER BY (AVG(l.price) * AVG(l.rating)) / (SQRT(COUNT(l.listing_id)) + 1) DESC
            LIMIT ?
        """, (limit,))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "name": row["ingredient_name"],
                "competition": row["competition"],
                "avg_price": row["avg_price"] or 0,
                "avg_rating": row["avg_rating"] or 0,
                "trending": row["trending_score"] > 0
            })
        return results

    def get_raw_price_opportunities(self) -> list:
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT 
                CASE 
                    WHEN price < 10 THEN '$0 - $10'
                    WHEN price < 25 THEN '$10 - $25'
                    WHEN price < 50 THEN '$25 - $50'
                    WHEN price < 100 THEN '$50 - $100'
                    ELSE '$100+'
                END as price_range,
                COUNT(*) as competition,
                AVG(rating) as avg_rating,
                SUM(review_count) as total_reviews
            FROM listings
            WHERE price > 0
            GROUP BY price_range
            ORDER BY avg_rating DESC, total_reviews DESC
        """)
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "range": row["price_range"],
                "competition": row["competition"],
                "rating": row["avg_rating"] or 0,
                "reviews": row["total_reviews"] or 0
            })
        return results

    def get_raw_shop_opportunities(self, limit=10) -> list:
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT 
                shop,
                COUNT(*) as catalog_size,
                AVG(price) as avg_price,
                AVG(rating) as avg_rating,
                SUM(review_count) as total_reviews
            FROM listings
            WHERE shop IS NOT NULL AND shop != ''
            GROUP BY shop
            HAVING catalog_size > 0
            ORDER BY (SUM(review_count) * AVG(rating)) / (catalog_size + 1) DESC
            LIMIT ?
        """, (limit,))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "shop": row["shop"],
                "catalog_size": row["catalog_size"],
                "avg_price": row["avg_price"] or 0,
                "avg_rating": row["avg_rating"] or 0,
                "reviews": row["total_reviews"] or 0
            })
        return results
    def get_global_stats(self) -> dict:
        """Return the global database statistics expected by SystemAnalyzer."""
        cursor = self.connection.cursor()

        cursor.execute("SELECT COUNT(*) FROM listings")
        listing_count = cursor.fetchone()[0] or 0

        cursor.execute("SELECT COUNT(DISTINCT shop) FROM listings WHERE shop IS NOT NULL AND shop != ''")
        shop_count = cursor.fetchone()[0] or 0

        cursor.execute("SELECT COUNT(DISTINCT ingredient_name) FROM listing_ingredients")
        ingredient_count = cursor.fetchone()[0] or 0

        cursor.execute("SELECT MAX(last_updated) FROM listings")
        last_scrape = cursor.fetchone()[0] or "Never"

        return {
            "listing_count": listing_count,
            "ingredient_count": ingredient_count,
            "shop_count": shop_count,
            "last_scrape": last_scrape,
        }
    def get_ai_audit_pending_count(self) -> int:
        """Return the number of listings that have not been AI audited."""
        cursor = self.connection.cursor()

        cursor.execute("""
            SELECT COUNT(*)
            FROM listings AS l
            LEFT JOIN listing_ai_audit AS a
                ON a.listing_id = l.listing_id
            WHERE a.listing_id IS NULL
        """)

        return cursor.fetchone()[0] or 0

    def get_next_ai_audit_batch(self, limit=5) -> list[dict]:
        """Return the next batch of listings that have no AI audit record."""
        cursor = self.connection.cursor()

        cursor.execute("""
            SELECT
                l.listing_id,
                l.title,
                l.description,
                l.shop,
                l.price,
                l.rating,
                l.review_count,
                l.category,
                l.materials,
                l.ingredients,
                l.listing_url
            FROM listings AS l
            LEFT JOIN listing_ai_audit AS a
                ON a.listing_id = l.listing_id
            WHERE a.listing_id IS NULL
            ORDER BY l.last_updated ASC, l.listing_id ASC
            LIMIT ?
        """, (int(limit),))

        return [dict(row) for row in cursor.fetchall()]

    def save_ai_audit_result(
        self,
        listing_id,
        classification,
        confidence,
        reason,
        model,
        status="COMPLETED",
    ):
        """Save an AI audit result without modifying the listing itself."""
        cursor = self.connection.cursor()

        cursor.execute("""
            INSERT INTO listing_ai_audit (
                listing_id,
                classification,
                confidence,
                reason,
                model,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(listing_id) DO UPDATE SET
                classification = excluded.classification,
                confidence = excluded.confidence,
                reason = excluded.reason,
                model = excluded.model,
                audited_at = CURRENT_TIMESTAMP,
                status = excluded.status
        """, (
            str(listing_id),
            classification,
            confidence,
            reason,
            model,
            status,
        ))

        self.connection.commit()