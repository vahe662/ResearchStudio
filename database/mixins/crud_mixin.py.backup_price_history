import logging
import time

from etsy_models.listing import Listing
from performance_tracker import TRACKER

logger = logging.getLogger(__name__)

class CrudMixin:
    def save(self, listing: Listing) -> None:
        """Persist listing to the database."""
        TRACKER.record_timestamp(listing.listing_id, "Repository save START")
        start_time = time.time()
        from ui.debug.debug_manager import DebugManager
        tracker = DebugManager.instance().listings()
        db_tracker = DebugManager.instance().database()
        tracker.save_started(listing.listing_id)
        start_save = time.perf_counter()
        try:
            cursor = self.connection.cursor()
            
            # Primary listing data
            sql = f"""
                INSERT INTO listings (
                    listing_id, title, description, shop, normalized_shop, price, price_min, price_max, 
                    currency, rating, review_count, bestseller, etsy_pick, category,
                    materials, ingredients, image_url, image_urls, listing_url, 
                    ships_from_country
                )
                VALUES ({','.join(['?']*20)})
                ON CONFLICT(listing_id) DO UPDATE SET
                    title=excluded.title,
                    description=excluded.description,
                    shop=excluded.shop,
                    normalized_shop=excluded.normalized_shop,
                    price=excluded.price,
                    price_min=excluded.price_min,
                    price_max=excluded.price_max,
                    currency=excluded.currency,
                    rating=excluded.rating,
                    review_count=excluded.review_count,
                    bestseller=excluded.bestseller,
                    etsy_pick=excluded.etsy_pick,
                    category=excluded.category,
                    materials=excluded.materials,
                    ingredients=excluded.ingredients,
                    image_url=excluded.image_url,
                    image_urls=excluded.image_urls,
                    listing_url=excluded.listing_url,
                    ships_from_country=excluded.ships_from_country,
                    last_updated=CURRENT_TIMESTAMP
            """
            waiting_time = time.perf_counter() - start_save
            db_tracker.query_started(sql, waiting_time=waiting_time)
            if not listing.title:
                logger.warning(
                    "Saving incomplete listing %s "
                    "shop=%r price=%r rating=%r reviews=%r",
                    listing.listing_id,
                    listing.shop,
                    listing.price,
                    listing.rating,
                    listing.review_count,
                )
            cursor.execute(sql, self._listing_values(listing))
            db_tracker.query_finished()
            
            TRACKER.increment_count("sqlite_commits")
            self.connection.commit()
            
            # Update structured extraction
            self._update_ingredients_extraction(listing)
        except Exception as e:
            logger.error(f"Error in CrudMixin.save: {e}")
            raise
        finally:
            duration = time.perf_counter() - start_save
            TRACKER.record_duration(listing.listing_id, "Repository save", time.time() - start_time)
            TRACKER.record_timestamp(listing.listing_id, "Repository save END")
            DebugManager.instance().performance().record_duration("Save Time", duration)
            tracker.save_finished(listing.listing_id)

    def exists(self, listing_id: str) -> bool:
        try:
            cursor = self.connection.cursor()
            TRACKER.increment_count("sqlite_selects")
            cursor.execute("SELECT 1 FROM listings WHERE listing_id = ?", (listing_id,))
            return cursor.fetchone() is not None
        except Exception as e:
            logger.error(f"Error in CrudMixin.exists: {e}")
            raise

    def get_by_listing_id(self, listing_id: str) -> Listing | None:
        try:
            cursor = self.connection.cursor()
            columns = "listing_id, title, description, shop, normalized_shop, price, price_min, price_max, currency, rating, review_count, bestseller, etsy_pick, category, materials, ingredients, image_url, image_urls, listing_url, ships_from_country"
            TRACKER.increment_count("sqlite_selects")
            cursor.execute(f"SELECT {columns} FROM listings WHERE listing_id = ?", (listing_id,))
            row = cursor.fetchone()
            if row:
                return self._row_to_listing(row)
            return None
        except Exception as e:
            logger.error(f"Error in CrudMixin.get_by_listing_id: {e}")
            raise

    def get_batch_by_ids(self, listing_ids: list[str]) -> dict[str, Listing]:
        if not listing_ids:
            return {}
        try:
            cursor = self.connection.cursor()
            columns = "listing_id, title, description, shop, normalized_shop, price, price_min, price_max, currency, rating, review_count, bestseller, etsy_pick, category, materials, ingredients, image_url, image_urls, listing_url, ships_from_country"
            # Split into chunks to avoid SQLite limit (usually 999)
            chunk_size = 900
            result = {}
            for i in range(0, len(listing_ids), chunk_size):
                chunk = listing_ids[i:i + chunk_size]
                placeholders = ",".join(["?"] * len(chunk))
                TRACKER.increment_count("sqlite_selects")
                cursor.execute(f"SELECT {columns} FROM listings WHERE listing_id IN ({placeholders})", chunk)
                rows = cursor.fetchall()
                for row in rows:
                    result[row["listing_id"]] = self._row_to_listing(row)
            return result
        except Exception as e:
            logger.error(f"Error in CrudMixin.get_batch_by_ids: {e}")
            raise

    def get_all(self, limit=1000) -> list[Listing]:
        """Return all listings ordered by last update."""
        cursor = self.connection.cursor()
        columns = "listing_id, title, description, shop, normalized_shop, price, price_min, price_max, currency, rating, review_count, bestseller, etsy_pick, category, materials, ingredients, image_url, image_urls, listing_url, ships_from_country"
        
        if limit is None:
            TRACKER.increment_count("sqlite_selects")
            cursor.execute(f"""
                 SELECT {columns}
                 FROM listings
                 ORDER BY last_updated DESC
             """)
        else:
            try:
                limit = int(limit)
            except Exception:
                raise ValueError(
                    f"Invalid limit passed to get_all(): {limit!r}"
                )

            TRACKER.increment_count("sqlite_selects")
            cursor.execute(f"""
                 SELECT {columns}
                 FROM listings
                 ORDER BY last_updated DESC
                 LIMIT ?
             """, (limit,))

        rows = cursor.fetchall()
        return [self._row_to_listing(row) for row in rows]

    def save_batch(self, listings: list[Listing]) -> None:
        """Persist multiple listings in a single transaction."""
        if not listings:
            return
        for l in listings:
            TRACKER.record_timestamp(l.listing_id, "Repository save START")
        start_time_all = time.time()
        from ui.debug.debug_manager import DebugManager
        db_tracker = DebugManager.instance().database()
        start_wait = time.perf_counter()
        try:
            cursor = self.connection.cursor()
            sql = f"""
                INSERT INTO listings (
                    listing_id, title, description, shop, normalized_shop, price, price_min, price_max, 
                    currency, rating, review_count, bestseller, etsy_pick, category,
                    materials, ingredients, image_url, image_urls, listing_url, 
                    ships_from_country
                )
                VALUES ({','.join(['?']*20)})
                ON CONFLICT(listing_id) DO UPDATE SET
                    title=excluded.title,
                    description=excluded.description,
                    shop=excluded.shop,
                    normalized_shop=excluded.normalized_shop,
                    price=excluded.price,
                    price_min=excluded.price_min,
                    price_max=excluded.price_max,
                    currency=excluded.currency,
                    rating=excluded.rating,
                    review_count=excluded.review_count,
                    bestseller=excluded.bestseller,
                    etsy_pick=excluded.etsy_pick,
                    category=excluded.category,
                    materials=excluded.materials,
                    ingredients=excluded.ingredients,
                    image_url=excluded.image_url,
                    image_urls=excluded.image_urls,
                    listing_url=excluded.listing_url,
                    ships_from_country=excluded.ships_from_country,
                    last_updated=CURRENT_TIMESTAMP
            """
            waiting_time = time.perf_counter() - start_wait
            db_tracker.query_started(f"BATCH INSERT ({len(listings)} rows)", waiting_time=waiting_time)
            cursor.executemany(sql, [self._listing_values(l) for l in listings])
            db_tracker.query_finished()
            
            # Update structured extraction for all (using the same cursor, no intermediate commits)
            for listing in listings:
                self._update_ingredients_extraction(listing, cursor=cursor, commit=False)

            start_commit = time.perf_counter()
            lid = listings[0].listing_id if listings else None
            if lid:
                DebugManager.instance().listings().db_commit_started(lid)
            try:
                TRACKER.increment_count("sqlite_commits")
                self.connection.commit()
            finally:
                if lid:
                    DebugManager.instance().listings().db_commit_finished(lid)
            duration = time.perf_counter() - start_commit
            DebugManager.instance().performance().record_duration("Database Commit", duration)
        except Exception as e:
            logger.error(f"Error in CrudMixin.save_batch: {e}")
            raise
        finally:
            duration = time.perf_counter() - start_wait
            duration_total = time.time() - start_time_all
            for l in listings:
                TRACKER.record_duration(l.listing_id, "Repository save", duration_total / len(listings))
                TRACKER.record_timestamp(l.listing_id, "Repository save END")
            DebugManager.instance().performance().record_duration("Save Batch", duration)

    def count(self) -> int:
        cursor = self.connection.cursor()
        TRACKER.increment_count("sqlite_selects")
        cursor.execute("SELECT COUNT(*) FROM listings")
        return cursor.fetchone()[0]

    def delete(self, listing_id: str) -> None:
        cursor = self.connection.cursor()
        cursor.execute("DELETE FROM listings WHERE listing_id = ?", (listing_id,))
        cursor.execute("DELETE FROM listing_ingredients WHERE listing_id = ?", (listing_id,))
        self.connection.commit()
