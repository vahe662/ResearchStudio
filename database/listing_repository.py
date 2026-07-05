import sqlite3

from models.listing import Listing


class ListingRepository:

    def __init__(self, database_path):

        self.connection = sqlite3.connect(database_path)

        self.create_table()

    def create_table(self):

        cursor = self.connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS listings (

                listing_id TEXT PRIMARY KEY,
                title TEXT,
                price REAL,
                shop TEXT,
                rating REAL,
                review_count INTEGER,
                image_url TEXT,
                listing_url TEXT

            )
        """)

        self.connection.commit()

    def save(self, listing: Listing):

        cursor = self.connection.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO listings (

                listing_id,
                title,
                price,
                shop,
                rating,
                review_count,
                image_url,
                listing_url

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?)

        """, (

            listing.listing_id,
            listing.title,
            listing.price,
            listing.shop,
            listing.rating,
            listing.review_count,
            listing.image_url,
            listing.listing_url

        ))

        self.connection.commit()

    def get_all(self):

        cursor = self.connection.cursor()

        cursor.execute("""
            SELECT
                listing_id,
                title,
                price,
                shop,
                rating,
                review_count,
                image_url,
                listing_url
            FROM listings
            ORDER BY title
        """)

        rows = cursor.fetchall()

        listings = []

        for row in rows:

            listing = Listing(
                listing_id=row[0],
                title=row[1],
                price=row[2],
                shop=row[3],
                rating=row[4],
                review_count=row[5],
                image_url=row[6],
                listing_url=row[7],
            )

            listings.append(listing)

        return listings