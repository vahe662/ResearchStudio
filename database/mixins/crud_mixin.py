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
        """Persist multiple listings in a single transaction and track price history."""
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

            # ---------------------------------------------------------
            # 1. Read the existing price data before updating listings.
            # ---------------------------------------------------------
            listing_ids = [str(listing.listing_id) for listing in listings]
            placeholders = ",".join(["?"] * len(listing_ids))

            cursor.execute(
                f"""
                SELECT listing_id, price, price_min, price_max, currency
                FROM listings
                WHERE listing_id IN ({placeholders})
                """,
                listing_ids,
            )

            previous_prices = {
                str(row[0]): {
                    "price": row[1],
                    "price_min": row[2],
                    "price_max": row[3],
                    "currency": row[4],
                }
                for row in cursor.fetchall()
            }

            # ---------------------------------------------------------
            # 2. Determine which listings already have history.
            # ---------------------------------------------------------
            cursor.execute(
                f"""
                SELECT DISTINCT listing_id
                FROM listing_price_history
                WHERE listing_id IN ({placeholders})
                """,
                listing_ids,
            )

            history_listing_ids = {
                str(row[0])
                for row in cursor.fetchall()
            }

            # ---------------------------------------------------------
            # 3. Build price-history rows.
            #
            # First observation:
            #   - new listing, OR
            #   - existing listing with no history yet
            #
            # Later observations:
            #   - only record a row when the actual price/range changes
            # ---------------------------------------------------------
            price_history_rows = []

            def normalize_price(value):
                if value is None:
                    return None

                try:
                    value = float(value)
                except (TypeError, ValueError):
                    return None

                # 0 and negative prices are treated as missing data.
                return None if value <= 0 else value

            for listing in listings:
                listing_id = str(listing.listing_id)

                new_price = normalize_price(
                    getattr(listing, "price", None)
                )
                new_price_min = normalize_price(
                    getattr(listing, "price_min", None)
                )
                new_price_max = normalize_price(
                    getattr(listing, "price_max", None)
                )
                new_currency = (
                    getattr(listing, "currency", None) or ""
                ).strip().upper()

                # No usable price at all.
                if (
                    new_price is None
                    and new_price_min is None
                    and new_price_max is None
                ):
                    continue

                # A single price is effectively a min/max price too.
                effective_new_min = (
                    new_price_min
                    if new_price_min is not None
                    else new_price
                )
                effective_new_max = (
                    new_price_max
                    if new_price_max is not None
                    else new_price
                )

                old = previous_prices.get(listing_id)

                # First-ever observation for this listing.
                if (
                    old is None
                    or listing_id not in history_listing_ids
                ):
                    price_history_rows.append(
                        (
                            listing_id,
                            new_price,
                            effective_new_min,
                            effective_new_max,
                            new_currency,
                        )
                    )
                    continue

                # Normalize the previous database values.
                old_price = normalize_price(old["price"])
                old_min = normalize_price(old["price_min"])
                old_max = normalize_price(old["price_max"])

                effective_old_min = (
                    old_min
                    if old_min is not None
                    else old_price
                )
                effective_old_max = (
                    old_max
                    if old_max is not None
                    else old_price
                )

                # IMPORTANT:
                # Currency/metadata changes alone are NOT price changes.
                changed = (
                    old_price != new_price
                    or effective_old_min != effective_new_min
                    or effective_old_max != effective_new_max
                )

                if changed:
                    price_history_rows.append(
                        (
                            listing_id,
                            new_price,
                            effective_new_min,
                            effective_new_max,
                            new_currency
                            or (old["currency"] or "").strip().upper(),
                        )
                    )

            # ---------------------------------------------------------
            # 4. Save the current listing data exactly as before.
            # ---------------------------------------------------------
            sql = f"""
                INSERT INTO listings (
                    listing_id, title, description, shop, normalized_shop,
                    price, price_min, price_max, currency, rating,
                    review_count, bestseller, etsy_pick, category,
                    materials, ingredients, image_url, image_urls,
                    listing_url, ships_from_country
                )
                VALUES ({','.join(['?'] * 20)})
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

            db_tracker.query_started(
                f"BATCH INSERT ({len(listings)} rows)",
                waiting_time=waiting_time
            )

            cursor.executemany(
                sql,
                [self._listing_values(l) for l in listings]
            )

            db_tracker.query_finished()

            # ---------------------------------------------------------
            # 5. Save price-history rows in the SAME transaction.
            # ---------------------------------------------------------
            if price_history_rows:
                history_sql = """
                    INSERT INTO listing_price_history (
                        listing_id,
                        price,
                        price_min,
                        price_max,
                        currency
                    )
                    VALUES (?, ?, ?, ?, ?)
                """

                cursor.executemany(
                    history_sql,
                    price_history_rows
                )

                logger.info(
                    "Price history: recorded %d observation(s) "
                    "for batch of %d listing(s)",
                    len(price_history_rows),
                    len(listings),
                )

            # ---------------------------------------------------------
            # 6. Existing ingredient extraction behavior.
            # ---------------------------------------------------------
            for listing in listings:
                self._update_ingredients_extraction(
                    listing,
                    cursor=cursor,
                    commit=False
                )

            # ---------------------------------------------------------
            # 7. Commit everything together.
            # ---------------------------------------------------------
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
            DebugManager.instance().performance().record_duration(
                "Database Commit",
                duration
            )

        except Exception as e:
            logger.error(
                f"Error in CrudMixin.save_batch: {e}"
            )
            raise

        finally:
            duration = time.perf_counter() - start_wait
            duration_total = time.time() - start_time_all

            for l in listings:
                TRACKER.record_duration(
                    l.listing_id,
                    "Repository save",
                    duration_total / len(listings)
                )
                TRACKER.record_timestamp(
                    l.listing_id,
                    "Repository save END"
                )

            DebugManager.instance().performance().record_duration(
                "Save Batch",
                duration
            )
    def count(self) -> int:
        cursor = self.connection.cursor()
        TRACKER.increment_count("sqlite_selects")
        cursor.execute("SELECT COUNT(*) FROM listings")
        return cursor.fetchone()[0]

    def get_cleanup_candidates(self) -> list[dict]:
        """
        Return high-confidence manual cleanup candidates.

        This method is read-only. It never deletes listings.
        """
        query = """
            SELECT
                listing_id,
                title,
                shop,
                price,
                rating,
                review_count,
                listing_url
            FROM listings
            WHERE
                (
                    LOWER(COALESCE(title, '')) LIKE '%soap%'
                    AND LOWER(COALESCE(title, '')) LIKE '%mold%'
                )
                OR
                (
                    LOWER(COALESCE(title, '')) LIKE '%soap%'
                    AND LOWER(COALESCE(title, '')) LIKE '%mould%'
                )
                OR
                (
                    LOWER(COALESCE(title, '')) LIKE '%soap%'
                    AND LOWER(COALESCE(title, '')) LIKE '%stamp%'
                )
                OR
                (
                    LOWER(COALESCE(title, '')) LIKE '%soap%'
                    AND LOWER(COALESCE(title, '')) LIKE '%embosser%'
                )
                OR
                (
                    LOWER(COALESCE(title, '')) LIKE '%bath bomb%'
                    AND LOWER(COALESCE(title, '')) LIKE '%mold%'
                )
                OR
                (
                    LOWER(COALESCE(title, '')) LIKE '%bath bomb%'
                    AND LOWER(COALESCE(title, '')) LIKE '%press%'
                )
                OR
                (
                    LOWER(COALESCE(title, '')) LIKE '%soap%'
                    AND LOWER(COALESCE(title, '')) LIKE '%machine%'
                )
                OR
                LOWER(COALESCE(title, '')) LIKE '%soap making kit%'
                OR
                LOWER(COALESCE(title, '')) LIKE '%soap supplies%'
            ORDER BY title COLLATE NOCASE
        """

        cursor = self.connection.cursor()
        cursor.execute(query)

        columns = [
            description[0]
            for description in cursor.description
        ]

        return [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

    def delete(self, listing_id: str) -> None:
        cursor = self.connection.cursor()

        cursor.execute(
            "DELETE FROM listing_price_history WHERE listing_id = ?",
            (listing_id,),
        )

        cursor.execute(
            "DELETE FROM listing_ingredients WHERE listing_id = ?",
            (listing_id,),
        )

        cursor.execute(
            "DELETE FROM listings WHERE listing_id = ?",
            (listing_id,),
        )

        self.connection.commit()

