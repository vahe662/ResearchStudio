import sqlite3
import json

class ExtractionMixin:
    def rebuild_ingredients_index(self, progress_callback=None) -> dict:
        """Process all listing descriptions to extract and index ingredients."""
        cursor = self.connection.cursor()
        cursor.execute("SELECT listing_id, description, title FROM listings")
        rows = cursor.fetchall()
        
        # Clear existing mappings
        cursor.execute("DELETE FROM listing_ingredients")
        cursor.execute("DELETE FROM ingredient_cooccurrence")
        
        count = 0
        total = len(rows)
        
        for row in rows:
            listing_id = row["listing_id"]
            description = row["description"] or ""
            title = row["title"] or ""
            
            # Combine title and description for better extraction
            text = f"{title}\n{description}"
            ingredients = self.extractor.extract(text)
            
            for ing in ingredients:
                cursor.execute(
                    "INSERT OR IGNORE INTO listing_ingredients (listing_id, ingredient_name) VALUES (?, ?)",
                    (listing_id, ing)
                )
            
            if ingredients:
                self._save_cooccurrences(ingredients, cursor)
                
            count += 1
            if progress_callback and count % 10 == 0:
                progress_callback(count, total)
                
        self.connection.commit()
        return {"processed": count, "total": total}

    def _update_ingredients_extraction(self, listing, cursor=None, commit=True) -> None:
        """Extract ingredients from description and update structured tables."""
        if not listing.description:
            return
            
        should_close = False
        if cursor is None:
            cursor = self.connection.cursor()
            should_close = True

        from ui.debug.debug_manager import DebugManager
        tracker = DebugManager.instance().listings()
        tracker.ingredient_parse_started(listing.listing_id)
        
        try:
            text = f"{listing.title}\n{listing.description}"
            ingredients = self.extractor.extract(text)
        finally:
            tracker.ingredient_parse_finished(listing.listing_id)
        
        # Clear old for this listing
        cursor.execute("DELETE FROM listing_ingredients WHERE listing_id = ?", (listing.listing_id,))
        
        for ing in ingredients:
            cursor.execute(
                "INSERT OR IGNORE INTO listing_ingredients (listing_id, ingredient_name) VALUES (?, ?)",
                (listing.listing_id, ing)
            )
            
        if ingredients:
            self._save_cooccurrences(ingredients, cursor)
            
        if commit:
            self.connection.commit()

    def _save_cooccurrences(self, ingredients: list, cursor: sqlite3.Cursor) -> None:
        """Update co-occurrence counts for a list of ingredients."""
        if len(ingredients) < 2:
            return
            
        # Sort to ensure ingredient_a < ingredient_b
        sorted_ings = sorted(list(set(ingredients)))
        
        for i in range(len(sorted_ings)):
            for j in range(i + 1, len(sorted_ings)):
                a, b = sorted_ings[i], sorted_ings[j]
                cursor.execute("""
                    INSERT INTO ingredient_cooccurrence (ingredient_a, ingredient_b, occurrence_count)
                    VALUES (?, ?, 1)
                    ON CONFLICT(ingredient_a, ingredient_b) DO UPDATE SET
                    occurrence_count = occurrence_count + 1
                """, (a, b))
