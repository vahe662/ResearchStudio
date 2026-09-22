import json
import sqlite3
from collections import Counter


class ShopRepository:
    """Queries and persistence for Etsy shop intelligence."""

    def __init__(self, database_path: str) -> None:
        self.database_path = database_path

    # =========================================================
    # Existing shop listing aggregation
    # =========================================================

    def get_all(
        self,
        search_text: str = "",
        limit: int | None = None,
    ) -> list[sqlite3.Row]:
        search_text = search_text.strip()

        where_clause = (
            "WHERE TRIM(COALESCE(shop, '')) <> ''"
        )
        parameters: list[str] = []

        if search_text:
            where_clause += (
                " AND LOWER(shop) LIKE LOWER(?)"
            )
            parameters.append(f"%{search_text}%")

        query = f"""
            SELECT
                MIN(TRIM(shop)) AS shop_name,
                COUNT(*) AS product_count,
                AVG(
                    CASE
                        WHEN price > 0 THEN price
                    END
                ) AS average_price,
                AVG(
                    CASE
                        WHEN rating > 0 THEN rating
                    END
                ) AS average_rating,
                COALESCE(
                    SUM(
                        CASE
                            WHEN review_count > 0
                            THEN review_count
                            ELSE 0
                        END
                    ),
                    0
                ) AS total_reviews,
                MIN(
                    CASE
                        WHEN price > 0 THEN price
                    END
                ) AS lowest_price,
                MAX(
                    CASE
                        WHEN price > 0 THEN price
                    END
                ) AS highest_price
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
            return connection.execute(
                query,
                parameters,
            ).fetchall()

    # =========================================================
    # Research search
    # =========================================================

    def search_shop_names(
        self,
        search_text: str = "",
    ) -> set[str]:
        """
        Find shop names whose saved listing data matches all
        search terms.

        Searches:
            shop
            title
            description
            category
            materials
            ingredients

        Each whitespace-separated term must match somewhere in
        the combined searchable listing data.
        """

        terms = [
            term.strip().lower()
            for term in str(search_text or "").split()
            if term.strip()
        ]

        if not terms:
            return set()

        searchable = """
            LOWER(COALESCE(shop, '')) ||
            ' ' ||
            LOWER(COALESCE(title, '')) ||
            ' ' ||
            LOWER(COALESCE(description, '')) ||
            ' ' ||
            LOWER(COALESCE(category, '')) ||
            ' ' ||
            LOWER(COALESCE(materials, '')) ||
            ' ' ||
            LOWER(COALESCE(ingredients, ''))
        """

        conditions = []
        parameters = []

        for term in terms:
            conditions.append(
                f"({searchable}) LIKE ?"
            )
            parameters.append(
                f"%{term}%"
            )

        query = f"""
            SELECT DISTINCT
                TRIM(shop) AS shop_name
            FROM listings
            WHERE TRIM(COALESCE(shop, '')) <> ''
              AND {' AND '.join(conditions)}
        """

        with sqlite3.connect(
            self.database_path
        ) as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return {
            str(row[0]).strip().lower()
            for row in rows
            if row[0]
        }

    # =========================================================
    # Research search
    # =========================================================

    def search_shop_names(
        self,
        search_text: str = "",
    ) -> set[str]:
        """
        Return normalized shop names whose saved listing data
        matches every whitespace-separated search term.

        Search fields:
            shop
            title
            description
            category
            materials
            ingredients
        """

        terms = [
            term.strip().casefold()
            for term in str(search_text or "").split()
            if term.strip()
        ]

        if not terms:
            return set()

        searchable = """
            LOWER(COALESCE(shop, '')) ||
            ' ' ||
            LOWER(COALESCE(title, '')) ||
            ' ' ||
            LOWER(COALESCE(description, '')) ||
            ' ' ||
            LOWER(COALESCE(category, '')) ||
            ' ' ||
            LOWER(COALESCE(materials, '')) ||
            ' ' ||
            LOWER(COALESCE(ingredients, ''))
        """

        conditions = []
        parameters = []

        for term in terms:
            conditions.append(
                f"({searchable}) LIKE ?"
            )
            parameters.append(
                f"%{term}%"
            )

        query = f"""
            SELECT DISTINCT
                TRIM(shop) AS shop_name
            FROM listings
            WHERE TRIM(COALESCE(shop, '')) <> ''
              AND {' AND '.join(conditions)}
        """

        with sqlite3.connect(
            self.database_path
        ) as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return {
            str(row[0]).strip().casefold()
            for row in rows
            if row[0]
        }

    # =========================================================
    # Existing shop details
    # =========================================================

    def get_details(self, shop_name):
        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row

            rows = connection.execute(
                """
                SELECT
                    title,
                    price,
                    rating,
                    review_count,
                    ingredients
                FROM listings
                WHERE LOWER(TRIM(shop))
                    = LOWER(TRIM(?))
                ORDER BY review_count DESC, rating DESC
                """,
                (shop_name,),
            ).fetchall()

        ingredients = Counter()
        keywords = Counter()

        for row in rows:
            try:
                ingredients.update(
                    json.loads(
                        row["ingredients"] or "[]"
                    )
                )
            except json.JSONDecodeError:
                pass

            title = row["title"] or ""

            keywords.update(
                word.lower()
                for word in title.split()
                if len(word) > 2
            )

        return {
            "listings": rows,
            "ingredients": ingredients.most_common(5),
            "keywords": keywords.most_common(5),
        }

    # =========================================================
    # Shop intelligence
    # =========================================================

    def save_shop_snapshot(self, shop_data: dict) -> None:
        """
        Save the current shop state and create a historical observation
        only when the observed values changed.

        Missing/unverified metrics are stored as NULL instead of being
        converted to zero.

        Expected parser keys:
            shop_id
            shop_name
            shop_url

            shop_review_count
            shop_review_status
            shop_review_source

            shop_rating
            shop_rating_status
            shop_rating_source

            sales_count
            sales_status
            sales_source

            admirers_count
            admirers_status
            admirers_source

            listings_total_count
            listings_status
            listings_source
        """

        shop_id = str(
            shop_data.get("shop_id") or ""
        ).strip()

        shop_name = str(
            shop_data.get("shop_name") or ""
        ).strip()

        if not shop_id:
            raise ValueError(
                "save_shop_snapshot(): missing shop_id"
            )

        if not shop_name:
            raise ValueError(
                "save_shop_snapshot(): missing shop_name"
            )

        shop_url = (
                shop_data.get("shop_url")
                or f"https://www.etsy.com/shop/{shop_name}"
        )

        # ---------------------------------------------------------
        # Preserve the distinction between:
        #   verified value
        #   missing value
        #   conflict
        # ---------------------------------------------------------

        review_status = (
                shop_data.get("shop_review_status")
                or "missing"
        )

        review_source = (
            shop_data.get("shop_review_source")
        )

        rating_status = (
                shop_data.get("shop_rating_status")
                or "missing"
        )

        rating_source = (
            shop_data.get("shop_rating_source")
        )

        sales_status = (
                shop_data.get("sales_status")
                or "missing"
        )

        sales_source = (
            shop_data.get("sales_source")
        )

        admirers_status = (
                shop_data.get("admirers_status")
                or "missing"
        )

        admirers_source = (
            shop_data.get("admirers_source")
        )

        listings_status = (
                shop_data.get("listings_status")
                or "missing"
        )

        listings_source = (
            shop_data.get("listings_source")
        )

        # ---------------------------------------------------------
        # Convert values only when they are actually available.
        # Missing/conflict values become NULL.
        # ---------------------------------------------------------

        rating = None

        if rating_status == "verified":
            raw_rating = shop_data.get(
                "shop_rating"
            )

            if raw_rating is not None:
                rating = float(raw_rating)

        review_count = None

        if review_status == "verified":
            raw_reviews = shop_data.get(
                "shop_review_count"
            )

            if raw_reviews is not None:
                review_count = int(raw_reviews)

        sales_count = None

        if sales_status == "verified":
            raw_sales = shop_data.get(
                "sales_count"
            )

            if raw_sales is not None:
                sales_count = int(raw_sales)

        admirers_count = None

        if admirers_status == "verified":
            raw_admirers = shop_data.get(
                "admirers_count"
            )

            if raw_admirers is not None:
                admirers_count = int(raw_admirers)

        listings_total_count = None

        if listings_status == "verified":
            raw_listings = shop_data.get(
                "listings_total_count"
            )

            if raw_listings is not None:
                listings_total_count = int(
                    raw_listings
                )

        with sqlite3.connect(
                self.database_path
        ) as connection:

            cursor = connection.cursor()

            # -----------------------------------------------------
            # Current stored shop record
            # -----------------------------------------------------
            cursor.execute(
                """
                SELECT
                    rating,
                    review_count,
                    sales_count,
                    admirers_count,
                    listings_total_count,
                    review_status,
                    review_source,
                    rating_status,
                    rating_source,
                    sales_status,
                    sales_source,
                    listings_status,
                    listings_source
                FROM shops
                WHERE shop_id = ?
                """,
                (shop_id,),
            )

            existing_shop = cursor.fetchone()

            # -----------------------------------------------------
            # Upsert current shop state
            # -----------------------------------------------------
            cursor.execute(
                """
                INSERT INTO shops (
                    shop_id,
                    shop_name,
                    shop_url,
                    rating,
                    review_count,
                    sales_count,
                    admirers_count,
                    listings_total_count,

                    review_status,
                    review_source,
                    rating_status,
                    rating_source,
                    sales_status,
                    sales_source,
                    listings_status,
                    listings_source,

                    first_seen,
                    last_seen,
                    status
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?,
                    CURRENT_TIMESTAMP,
                    CURRENT_TIMESTAMP,
                    'candidate'
                )
                ON CONFLICT(shop_id) DO UPDATE SET
                    shop_name = excluded.shop_name,
                    shop_url = excluded.shop_url,

                    rating = excluded.rating,
                    review_count = excluded.review_count,
                    sales_count = excluded.sales_count,
                    admirers_count = excluded.admirers_count,
                    listings_total_count =
                        excluded.listings_total_count,

                    review_status =
                        excluded.review_status,
                    review_source =
                        excluded.review_source,

                    rating_status =
                        excluded.rating_status,
                    rating_source =
                        excluded.rating_source,

                    sales_status =
                        excluded.sales_status,
                    sales_source =
                        excluded.sales_source,

                    listings_status =
                        excluded.listings_status,
                    listings_source =
                        excluded.listings_source,

                    last_seen = CURRENT_TIMESTAMP
                """,
                (
                    shop_id,
                    shop_name,
                    shop_url,

                    rating,
                    review_count,
                    sales_count,
                    admirers_count,
                    listings_total_count,

                    review_status,
                    review_source,
                    rating_status,
                    rating_source,
                    sales_status,
                    sales_source,
                    listings_status,
                    listings_source,
                ),
            )

            # -----------------------------------------------------
            # Determine whether we have a meaningful new
            # observation.
            #
            # A change in value OR verification state/source counts.
            # This is important because:
            #
            #   missing -> verified
            #
            # is itself meaningful even when the numeric value
            # happens to be zero.
            # -----------------------------------------------------

            changed = (
                    existing_shop is None
                    or existing_shop[0] != rating
                    or existing_shop[1] != review_count
                    or existing_shop[2] != sales_count
                    or existing_shop[3] != admirers_count
                    or existing_shop[4] != listings_total_count

                    or existing_shop[5] != review_status
                    or existing_shop[6] != review_source

                    or existing_shop[7] != rating_status
                    or existing_shop[8] != rating_source

                    or existing_shop[9] != sales_status
                    or existing_shop[10] != sales_source

                    or existing_shop[11] != listings_status
                    or existing_shop[12] != listings_source
            )

            # -----------------------------------------------------
            # Historical observation
            # -----------------------------------------------------
            if changed:
                cursor.execute(
                    """
                    INSERT INTO shop_history (
                        shop_id,
                        rating,
                        review_count,
                        sales_count,
                        admirers_count,
                        listings_total_count,

                        review_status,
                        review_source,
                        rating_status,
                        rating_source,
                        sales_status,
                        sales_source,
                        listings_status,
                        listings_source
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    (
                        shop_id,

                        rating,
                        review_count,
                        sales_count,
                        admirers_count,
                        listings_total_count,

                        review_status,
                        review_source,
                        rating_status,
                        rating_source,
                        sales_status,
                        sales_source,
                        listings_status,
                        listings_source,
                    ),
                )
    # =========================================================
    # Shop history
    # =========================================================

    def get_history(
        self,
        shop_id: str,
        limit: int | None = None,
    ) -> list[sqlite3.Row]:
        query = """
            SELECT
                id,
                shop_id,
                observed_at,
                rating,
                review_count,
                sales_count,
                admirers_count,
                listings_total_count
            FROM shop_history
            WHERE shop_id = ?
            ORDER BY observed_at ASC, id ASC
        """

        parameters = [str(shop_id)]

        if limit is not None:
            query = """
                SELECT *
                FROM (
                    SELECT
                        id,
                        shop_id,
                        observed_at,
                        rating,
                        review_count,
                        sales_count,
                        admirers_count,
                        listings_total_count
                    FROM shop_history
                    WHERE shop_id = ?
                    ORDER BY observed_at DESC, id DESC
                    LIMIT ?
                )
                ORDER BY observed_at ASC, id ASC
            """
            parameters.append(int(limit))

        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row
            return connection.execute(
                query,
                parameters,
            ).fetchall()

    def get_shop(
            self,
            shop_id: str,
    ) -> sqlite3.Row | None:
        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row

            return connection.execute(
                """
                SELECT
                    shop_id,
                    shop_name,
                    shop_url,
                    rating,
                    review_count,
                    sales_count,
                    admirers_count,
                    listings_total_count,
                    first_seen,
                    last_seen,
                    status
                FROM shops
                WHERE shop_id = ?
                """,
                (str(shop_id),),
            ).fetchone()

    def get_shop_by_name(
            self,
            shop_name: str,
    ) -> sqlite3.Row | None:
        """Return the tracked shop record matching a shop name."""

        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row

            return connection.execute(
                """
                SELECT
                    shop_id,
                    shop_name,
                    shop_url,
                    rating,
                    review_count,
                    sales_count,
                    admirers_count,
                    listings_total_count,
                    first_seen,
                    last_seen,
                    status
                FROM shops
                WHERE LOWER(TRIM(shop_name))
                    = LOWER(TRIM(?))
                LIMIT 1
                """,
                (shop_name,),
            ).fetchone()


    # =========================================================
    # Tracking state
    # =========================================================

    def set_status(
        self,
        shop_id: str,
        status: str,
    ) -> None:
        allowed = {
            "candidate",
            "tracked",
            "ignored",
        }

        status = status.lower().strip()

        if status not in allowed:
            raise ValueError(
                f"Invalid shop status: {status!r}"
            )

        with sqlite3.connect(self.database_path) as connection:
            connection.execute(
                """
                UPDATE shops
                SET status = ?,
                    last_seen = CURRENT_TIMESTAMP
                WHERE shop_id = ?
                """,
                (
                    status,
                    str(shop_id),
                ),
            )

    # =========================================================
    # Trend calculation
    # =========================================================
    def get_all_shop_signals(
            self,
            search_text: str = "",
            limit: int | None = None,
    ) -> list[dict]:
        """
        Return all shops represented by saved listings.

        Shops with a saved shop-page snapshot receive trend data.
        Shops without shop-history data remain visible with
        direction='insufficient_data'.

        Each result always contains:
            shop
            tracked
            signals
        """

        # ---------------------------------------------------------
        # Existing shop aggregation from listings.
        # This keeps all existing shops visible.
        # ---------------------------------------------------------
        shops = self.get_all(
            search_text=search_text,
            limit=limit,
        )

        # ---------------------------------------------------------
        # Load captured shop-page records.
        # ---------------------------------------------------------
        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row

            tracked_rows = connection.execute(
                """
                SELECT
                    shop_id,
                    shop_name,
                    shop_url,
                    rating,
                    review_count,
                    sales_count,
                    admirers_count,
                    listings_total_count,
                    first_seen,
                    last_seen,
                    status
                FROM shops
                """
            ).fetchall()

        tracked_by_name = {
            str(row["shop_name"]).strip().lower(): row
            for row in tracked_rows
        }

        results = []

        # ---------------------------------------------------------
        # Combine existing listing-shop data with shop history.
        # ---------------------------------------------------------
        for shop in shops:
            shop_name = str(
                shop["shop_name"] or ""
            ).strip()

            tracked = tracked_by_name.get(
                shop_name.lower()
            )

            if tracked is not None:
                signals = self.get_shop_signals(
                    str(tracked["shop_id"])
                )
            else:
                signals = {
                    "direction": "insufficient_data",
                    "current": {},
                    "periods": {},
                }

            results.append(
                {
                    "shop": shop,
                    "tracked": tracked,
                    "signals": signals,
                }
            )

        return results

    def get_trend(
            self,
            shop_id: str,
            days: int = 30,
    ) -> dict:
        """
        Calculate review growth over an approximate time window.

        The observation closest to the requested cutoff is used,
        allowing normal scraper timing differences.
        """

        from datetime import datetime, timedelta

        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row

            rows = connection.execute(
                """
                SELECT
                    observed_at,
                    review_count
                FROM shop_history
                WHERE shop_id = ?
                ORDER BY observed_at DESC, id DESC
                """,
                (str(shop_id),),
            ).fetchall()

        if not rows:
            return {
                "current_reviews": 0,
                "previous_reviews": 0,
                "review_change": 0,
                "review_change_percent": 0.0,
                "direction": "unknown",
            }

        # Most recent observation.
        current = rows[0]

        current_reviews = int(
            current["review_count"] or 0
        )

        try:
            current_time = datetime.fromisoformat(
                str(current["observed_at"])
            )
        except ValueError:
            current_time = datetime.now()

        target_time = current_time - timedelta(days=days)

        # Find the observation closest to the requested target date.
        # This prevents a 30-day check from failing because the scrape
        # happened 1-2 minutes before/after the exact cutoff.
        best_row = None
        best_distance = None

        for row in rows[1:]:
            try:
                observed = datetime.fromisoformat(
                    str(row["observed_at"])
                )
            except ValueError:
                continue

            distance = abs(
                (observed - target_time).total_seconds()
            )

            if best_distance is None or distance < best_distance:
                best_row = row
                best_distance = distance

        if best_row is None:
            return {
                "current_reviews": current_reviews,
                "previous_reviews": 0,
                "review_change": 0,
                "review_change_percent": 0.0,
                "direction": "insufficient_data",
            }

        previous_reviews = int(
            best_row["review_count"] or 0
        )

        change = current_reviews - previous_reviews

        if previous_reviews > 0:
            change_percent = (
                                     change / previous_reviews
                             ) * 100.0
        else:
            change_percent = 0.0

        if change > 0:
            direction = "up"
        elif change < 0:
            direction = "down"
        else:
            direction = "stable"

        return {
            "current_reviews": current_reviews,
            "previous_reviews": previous_reviews,
            "review_change": change,
            "review_change_percent": change_percent,
            "direction": direction,
        }

    def get_shop_signals(self, shop_id: str) -> dict:
        """
        Compare the latest shop observation with historical observations.

        Returns review, rating, sales, and listing-count changes for
        approximately 30, 90, 180, and 365 days.

        A period is only marked available when there is a real historical
        observation reasonably close to that period. Older observations are
        never reused for longer periods.
        """

        from datetime import datetime, timedelta

        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row

            rows = connection.execute(
                """
                SELECT
                    observed_at,
                    rating,
                    review_count,
                    sales_count,
                    admirers_count,
                    listings_total_count
                FROM shop_history
                WHERE shop_id = ?
                ORDER BY observed_at ASC, id ASC
                """,
                (str(shop_id),),
            ).fetchall()

        if not rows:
            return {
                "direction": "unknown",
                "current": {},
                "periods": {},
            }

        latest = rows[-1]

        try:
            latest_time = datetime.fromisoformat(
                str(latest["observed_at"])
            )
        except ValueError:
            latest_time = datetime.now()

        latest_reviews = (
            latest["review_count"]
            if latest["review_count"] is not None
            else None
        )

        latest_rating = (
            latest["rating"]
            if latest["rating"] is not None
            else None
        )

        latest_sales = (
            latest["sales_count"]
            if latest["sales_count"] is not None
            else None
        )

        latest_listings = (
            latest["listings_total_count"]
            if latest["listings_total_count"] is not None
            else None
        )

        periods = {}

        # Maximum timing tolerance around the requested period.
        # This handles normal scraper scheduling differences without
        # allowing a 30-day observation to masquerade as a 365-day one.
        tolerance_days = 7

        for days in (30, 90, 180, 365):
            target_time = latest_time - timedelta(days=days)
            tolerance = timedelta(days=tolerance_days)

            best_row = None
            best_distance = None

            for row in rows[:-1]:
                try:
                    observed = datetime.fromisoformat(
                        str(row["observed_at"])
                    )
                except ValueError:
                    continue

                distance = abs(
                    observed - target_time
                )

                # Only accept an observation within the allowed window.
                if distance > tolerance:
                    continue

                if (
                        best_distance is None
                        or distance < best_distance
                ):
                    best_row = row
                    best_distance = distance

            if best_row is None:
                periods[days] = {
                    "available": False,
                    "review_change": 0,
                    "rating_change": 0.0,
                    "sales_change": 0,
                    "listing_change": 0,
                }
                continue

            old_reviews = (
                best_row["review_count"]
                if best_row["review_count"] is not None
                else None
            )

            old_rating = (
                best_row["rating"]
                if best_row["rating"] is not None
                else None
            )

            old_sales = (
                best_row["sales_count"]
                if best_row["sales_count"] is not None
                else None
            )

            old_listings = (
                best_row["listings_total_count"]
                if best_row["listings_total_count"] is not None
                else None
            )
            periods[days] = {
                "available": True,
                "review_change": (
                    latest_reviews - old_reviews
                    if latest_reviews is not None
                       and old_reviews is not None
                    else None
                ),

                "rating_change": (
                    latest_rating - old_rating
                    if latest_rating is not None
                       and old_rating is not None
                    else None
                ),

                "sales_change": (
                    latest_sales - old_sales
                    if latest_sales is not None
                       and old_sales is not None
                    else None
                ),

                "listing_change": (
                    latest_listings - old_listings
                    if latest_listings is not None
                       and old_listings is not None
                    else None
                ),
                "previous_reviews": old_reviews,
                "previous_rating": old_rating,
                "previous_sales": old_sales,
                "previous_listings": old_listings,
                "observed_at": str(
                    best_row["observed_at"]
                ),
            }

        # Primary short-term direction.
        direction = "stable"

        p30 = periods.get(30, {})

        if p30.get("available"):
            review_change = p30.get("review_change")
            rating_change = p30.get("rating_change")

            if (
                    (
                            review_change is not None
                            and review_change > 0
                    )
                    or (
                    rating_change is not None
                    and rating_change > 0.02
            )
            ):
                direction = "up"

            elif (
                    (
                            review_change is not None
                            and review_change < 0
                    )
                    or (
                            rating_change is not None
                            and rating_change < -0.02
                    )
            ):
                direction = "down"

            else:
                direction = "stable"

        else:
            direction = "insufficient_data"

        return {
            "direction": direction,
            "current": {
                "reviews": latest_reviews,
                "rating": latest_rating,
                "sales": latest_sales,
                "listings": latest_listings,
                "observed_at": str(
                    latest["observed_at"]
                ),
            },
            "periods": periods,
        }
    def get_all_trends(
        self,
        days: int = 30,
        limit: int | None = None,
    ) -> list[dict]:
        """
        Return shops with their current review-growth direction.
        """

        with sqlite3.connect(self.database_path) as connection:
            connection.row_factory = sqlite3.Row

            query = """
                SELECT
                    shop_id,
                    shop_name,
                    shop_url,
                    rating,
                    review_count,
                    sales_count,
                    admirers_count,
                    listings_total_count,
                    status,
                    first_seen,
                    last_seen
                FROM shops
                ORDER BY review_count DESC
            """

            if limit is not None:
                query += " LIMIT ?"
                rows = connection.execute(
                    query,
                    (int(limit),),
                ).fetchall()
            else:
                rows = connection.execute(
                    query
                ).fetchall()

        results = []

        for row in rows:
            trend = self.get_trend(
                row["shop_id"],
                days=days,
            )

            results.append({
                "shop": row,
                "trend": trend,
            })

        return results