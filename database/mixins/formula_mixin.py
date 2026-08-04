import sqlite3
import json
from datetime import datetime

class FormulaMixin:
    def find_similar_products(self, ingredients: list) -> list:
        """Find the most similar products using the ingredient database."""
        if not ingredients:
            return []
            
        cursor = self.connection.cursor()
        
        # We'll use a Jaccard-like similarity or simply count common ingredients
        placeholders = ', '.join(['?'] * len(ingredients))
        query = f"""
            SELECT 
                li.listing_id,
                COUNT(*) as common_count,
                l.title,
                l.shop,
                l.price,
                l.rating,
                l.review_count,
                l.listing_url,
                (SELECT COUNT(*) FROM listing_ingredients WHERE listing_id = li.listing_id) as total_count
            FROM listing_ingredients li
            JOIN listings l ON li.listing_id = l.listing_id
            WHERE li.ingredient_name IN ({placeholders})
            GROUP BY li.listing_id
            ORDER BY common_count DESC, l.rating DESC
        """
        
        cursor.execute(query, ingredients)
        results = []
        for row in cursor.fetchall():
            common = row["common_count"]
            total = row["total_count"]
            input_total = len(ingredients)
            
            # Simple similarity: (2 * common) / (total + input_total)
            similarity = (2.0 * common / (total + input_total)) * 100
            
            results.append({
                "listing_id": row["listing_id"],
                "similarity": similarity,
                "score": common,
                "title": row["title"],
                "shop": row["shop"],
                "price": row["price"] or 0,
                "rating": row["rating"] or 0,
                "review_count": row["review_count"] or 0,
                "listing_url": row["listing_url"]
            })
            
        # Re-sort by similarity
        return sorted(results, key=lambda x: x['similarity'], reverse=True)

    def get_formula_analysis(self, formula: list, matched_ids: list) -> dict:
        if not matched_ids:
            return {}
            
        cursor = self.connection.cursor()
        placeholders = ', '.join(['?'] * len(matched_ids))
        
        # Common ingredients in matched products
        cursor.execute(f"""
            SELECT ingredient_name, COUNT(*) as count
            FROM listing_ingredients
            WHERE listing_id IN ({placeholders})
            GROUP BY ingredient_name
            ORDER BY count DESC
        """, matched_ids)
        
        common_in_matches = [r[0] for r in cursor.fetchall()]
        formula_set = set(i.lower() for i in formula)
        
        common = [i for i in common_in_matches if i.lower() in formula_set]
        missing = [i for i in common_in_matches if i.lower() not in formula_set]
        unique = [i for i in formula if i.lower() not in [c.lower() for c in common_in_matches]]
        
        # Suggested pairings (from co-occurrence)
        suggested = []
        if common:
            ing_placeholders = ', '.join(['?'] * len(common[:5]))
            cursor.execute(f"""
                SELECT ingredient_b, SUM(occurrence_count) as total
                FROM ingredient_cooccurrence
                WHERE ingredient_a IN ({ing_placeholders})
                AND ingredient_b NOT IN ({ing_placeholders})
                GROUP BY ingredient_b
                ORDER BY total DESC
                LIMIT 10
            """, common[:5] + common[:5])
            suggested = [r[0] for r in cursor.fetchall() if r[0].lower() not in formula_set]
            
        # Categorized Top Ingredients
        def get_top_by_cat(cat_names):
            cursor.execute(f"""
                SELECT li.ingredient_name, COUNT(*) as count
                FROM listing_ingredients li
                JOIN listings l ON li.listing_id = l.listing_id
                WHERE li.listing_id IN ({placeholders})
                AND li.ingredient_name IN (
                    SELECT name FROM ingredients WHERE category_id IN (
                        SELECT id FROM ingredient_categories WHERE name IN ({','.join(['?']*len(cat_names))})
                    )
                )
                GROUP BY li.ingredient_name
                ORDER BY count DESC
                LIMIT 5
            """, matched_ids + cat_names)
            return [r[0] for r in cursor.fetchall()]

        return {
            "common": common,
            "missing": missing,
            "unique": unique,
            "suggested_pairings": suggested,
            "top_surfactants": get_top_by_cat(["Surfactants"]),
            "top_conditioners": get_top_by_cat(["Conditioning Agents", "Conditioners"]),
            "top_oils": get_top_by_cat(["Oils", "Carrier Oils"]),
            "top_butters": get_top_by_cat(["Butters"])
        }

    def get_formula_market_analysis(self, matched_ids: list) -> dict:
        if not matched_ids:
            return {}
            
        cursor = self.connection.cursor()
        placeholders = ', '.join(['?'] * len(matched_ids))
        
        cursor.execute(f"""
            SELECT 
                AVG(price) as avg_price,
                AVG(rating) as avg_rating,
                AVG(review_count) as avg_reviews,
                COUNT(*) as count
            FROM listings
            WHERE listing_id IN ({placeholders})
        """, matched_ids)
        stats = cursor.fetchone()
        
        # Price Segments
        cursor.execute(f"""
            SELECT 
                SUM(CASE WHEN price < 15 THEN 1 ELSE 0 END) as budget,
                SUM(CASE WHEN price >= 15 AND price < 30 THEN 1 ELSE 0 END) as mid,
                SUM(CASE WHEN price >= 30 AND price < 60 THEN 1 ELSE 0 END) as premium,
                SUM(CASE WHEN price >= 60 THEN 1 ELSE 0 END) as luxury
            FROM listings
            WHERE listing_id IN ({placeholders})
        """, matched_ids)
        segments = cursor.fetchone()
        
        return {
            "est_price": stats["avg_price"] or 0,
            "avg_rating": stats["avg_rating"] or 0,
            "avg_reviews": stats["avg_reviews"] or 0,
            "count": stats["count"],
            "budget": segments["budget"] or 0,
            "mid": segments["mid"] or 0,
            "premium": segments["premium"] or 0,
            "luxury": segments["luxury"] or 0,
            "competition": "Low" if stats["count"] < 20 else ("Moderate" if stats["count"] < 100 else "High"),
            "confidence": min(100, stats["count"] * 2)
        }

    def save_formula_history(self, name: str, ingredients: list, notes: str = "") -> None:
        cursor = self.connection.cursor()
        cursor.execute("""
            INSERT INTO recipes (name, notes, formula_json, updated_at)
            VALUES (?, ?, ?, ?)
        """, (name, notes, json.dumps(ingredients), datetime.now().isoformat()))
        self.connection.commit()
