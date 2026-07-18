import json
import sqlite3

from etsy_models.listing import Listing


class ListingRepository:

    def __init__(self, database_path: str) -> None:

        self.connection = sqlite3.connect(database_path)
        self.connection.row_factory = sqlite3.Row

        # Enable SQLite foreign key support
        self.connection.execute("PRAGMA foreign_keys = ON")

        self.create_table()

    # ---------------------------------------------------------
    # Database Schema
    # ---------------------------------------------------------

    def create_table(self) -> None:

        cursor = self.connection.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS listings (

            listing_id TEXT PRIMARY KEY,

            title TEXT,
            description TEXT,

            shop TEXT,

            price REAL,
            price_min REAL,
            price_max REAL,

            currency TEXT,

            rating REAL,
            review_count INTEGER,

            bestseller INTEGER DEFAULT 0,
            etsy_pick INTEGER DEFAULT 0,

            category TEXT,

            materials TEXT,
            ingredients TEXT,

            image_url TEXT,
            image_urls TEXT,

            listing_url TEXT,

            ships_from_country TEXT,

            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP

        )
        """)

        self.connection.commit()

    # ---------------------------------------------------------
    # JSON Helpers
    # ---------------------------------------------------------

    @staticmethod
    def _to_json(value: list | None) -> str:

        if value is None:
            return "[]"

        return json.dumps(value)

    @staticmethod
    def _from_json(value: str | None) -> list:

        if not value:
            return []

        try:
            return json.loads(value)

        except Exception:
            return []

    # ---------------------------------------------------------
    # Listing -> Database Row
    # ---------------------------------------------------------

    def _listing_values(
        self,
        listing: Listing
    ) -> tuple:

        return (

            listing.listing_id,

            listing.title,
            listing.description,

            listing.shop,

            listing.price,
            listing.price_min,
            listing.price_max,

            listing.currency,

            listing.rating,
            listing.review_count,

            int(listing.bestseller),
            int(listing.etsy_pick),

            listing.category,

            self._to_json(listing.materials),
            self._to_json(listing.ingredients),

            listing.image_url,
            self._to_json(listing.image_urls),

            listing.listing_url,

            listing.ships_from_country

        )

    # ---------------------------------------------------------
    # Database Row -> Listing
    # ---------------------------------------------------------

    def _row_to_listing(
        self,
        row: sqlite3.Row | None
    ) -> Listing | None:

        if row is None:
            return None

        return Listing(

            listing_id=row["listing_id"],

            title=row["title"],
            description=row["description"],

            shop=row["shop"],

            price=row["price"],
            price_min=row["price_min"],
            price_max=row["price_max"],

            currency=row["currency"],

            rating=row["rating"],
            review_count=row["review_count"],

            bestseller=bool(row["bestseller"]),
            etsy_pick=bool(row["etsy_pick"]),

            category=row["category"],

            materials=self._from_json(
                row["materials"]
            ),

            ingredients=self._from_json(
                row["ingredients"]
            ),

            image_url=row["image_url"],

            image_urls=self._from_json(
                row["image_urls"]
            ),

            listing_url=row["listing_url"],

            ships_from_country=row["ships_from_country"]

        )

    # ---------------------------------------------------------
    # Save (UPSERT)
    # ---------------------------------------------------------

    def save(
        self,
        listing: Listing
    ) -> None:
        cursor = self.connection.cursor()

        cursor.execute("""
            INSERT INTO listings (

                listing_id,

                title,
                description,

                shop,

                price,
                price_min,
                price_max,

                currency,

                rating,
                review_count,

                bestseller,
                etsy_pick,

                category,

                materials,
                ingredients,

                image_url,
                image_urls,

                listing_url,

                ships_from_country

            )
            VALUES (

                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?

            )

            ON CONFLICT(listing_id)
            DO UPDATE SET

                title = excluded.title,
                description = excluded.description,

                shop = excluded.shop,

                price = excluded.price,
                price_min = excluded.price_min,
                price_max = excluded.price_max,

                currency = excluded.currency,

                rating = excluded.rating,
                review_count = excluded.review_count,

                bestseller = excluded.bestseller,
                etsy_pick = excluded.etsy_pick,

                category = excluded.category,

                materials = excluded.materials,
                ingredients = excluded.ingredients,

                image_url = excluded.image_url,
                image_urls = excluded.image_urls,

                listing_url = excluded.listing_url,

                ships_from_country = excluded.ships_from_country,

                last_updated = CURRENT_TIMESTAMP;

            """, self._listing_values(listing))

        self.connection.commit()

        # ---------------------------------------------------------
        # Exists
        # ---------------------------------------------------------

    def exists(
            self,
            listing_id: str
    ) -> bool:

        cursor = self.connection.cursor()

        cursor.execute(
            """
            SELECT 1
            FROM listings
            WHERE listing_id = ?
            LIMIT 1
            """,
            (listing_id,)
        )

        return cursor.fetchone() is not None

        # ---------------------------------------------------------
        # Get Listing
        # ---------------------------------------------------------

    def get_by_listing_id(
            self,
            listing_id: str
    ) -> Listing | None:

        cursor = self.connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM listings
            WHERE listing_id = ?
            """,
            (listing_id,)
        )

        row = cursor.fetchone()

        return self._row_to_listing(row)

        # ---------------------------------------------------------
        # Get All Listings
        # ---------------------------------------------------------

    def get_all(self) -> list[Listing]:

        cursor = self.connection.cursor()

        cursor.execute("""
                SELECT *
                FROM listings
                ORDER BY title
            """)

        rows = cursor.fetchall()

        return [
            self._row_to_listing(row)
            for row in rows
        ]

        # ---------------------------------------------------------
        # Count
        # ---------------------------------------------------------

    def count(self) -> int:

        cursor = self.connection.cursor()

        cursor.execute(
            "SELECT COUNT(*) FROM listings"
        )

        row = cursor.fetchone()

        return row[0]

        # ---------------------------------------------------------
        # Delete
        # ---------------------------------------------------------

    def delete(
            self,
            listing_id: str
    ) -> None:

        cursor = self.connection.cursor()

        cursor.execute(
            """
            DELETE FROM listings
            WHERE listing_id = ?
            """,
            (listing_id,)
        )

        self.connection.commit()

        # ---------------------------------------------------------
        # Close
        # ---------------------------------------------------------

    def close(self) -> None:

        self.connection.close()