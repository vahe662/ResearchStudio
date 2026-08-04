import sqlite3
import json
import logging
from etsy_models.listing import Listing
from analysis.ingredient_extractor import IngredientExtractor

from database.repository_base import BaseRepository
from database.mixins.crud_mixin import CrudMixin
from database.mixins.analytics_mixin import AnalyticsMixin
from database.mixins.ingredient_mixin import IngredientMixin
from database.mixins.formula_mixin import FormulaMixin
from database.mixins.extraction_mixin import ExtractionMixin
from database.mixins.search_mixin import SearchMixin

class ListingRepository(
    BaseRepository,
    CrudMixin,
    AnalyticsMixin,
    IngredientMixin,
    FormulaMixin,
    ExtractionMixin,
    SearchMixin
):
    """
    Unified repository for Etsy listings, managing persistence, 
    market analytics, ingredient exploration, and formula comparisons.
    """
    def __init__(self, database_path: str) -> None:
        super().__init__(database_path)
        self.create_table()
        self.extractor = IngredientExtractor()

    def create_table(self) -> None:
        cursor = self.connection.cursor()
        
        # Main listings table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS listings (
                listing_id TEXT PRIMARY KEY,
                title TEXT,
                description TEXT,
                shop TEXT,
                normalized_shop TEXT,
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
        
        # Performance Indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_listings_shop ON listings(shop)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_listings_normalized_shop ON listings(normalized_shop)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_listings_category ON listings(category)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_listings_price ON listings(price)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_listings_rating ON listings(rating)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_listings_last_updated ON listings(last_updated)")
        
        # Intersection tables are handled in database.py or their respective repository initializers,
        # but we ensure they exist here if they are critical to ListingRepository operations.
        
        self.connection.commit()

    def _listing_values(self, listing: Listing) -> tuple:
        # Populate normalized_shop if missing
        if not listing.normalized_shop and listing.shop:
            listing.normalized_shop = listing.shop.lower().strip()

        return (
            listing.listing_id,
            listing.title,
            listing.description,
            listing.shop,
            listing.normalized_shop,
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

    def _row_to_listing(self, row: sqlite3.Row) -> Listing:
        return Listing(
            listing_id=row["listing_id"],
            title=row["title"],
            description=row["description"],
            shop=row["shop"],
            normalized_shop=row["normalized_shop"] if "normalized_shop" in row.keys() else "",
            price=row["price"],
            price_min=row["price_min"],
            price_max=row["price_max"],
            currency=row["currency"],
            rating=row["rating"],
            review_count=row["review_count"],
            bestseller=bool(row["bestseller"]),
            etsy_pick=bool(row["etsy_pick"]),
            category=row["category"],
            materials=self._from_json(row["materials"]),
            ingredients=self._from_json(row["ingredients"]),
            image_url=row["image_url"],
            image_urls=self._from_json(row["image_urls"]),
            listing_url=row["listing_url"],
            ships_from_country=row["ships_from_country"]
        )
