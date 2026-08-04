import unittest
import os
import sqlite3
from database.database import create_database, DATABASE
import database.database
from database.listing_repository import ListingRepository
from database.supplier_repository import SupplierRepository
from database.ingredient_repository import IngredientRepository
from analysis.market_analyzer import MarketAnalyzer
from analysis.ingredient_analyzer import IngredientAnalyzer
from etsy_models.listing import Listing

class TestIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_db = "tests/test_etsy.db"
        if os.path.exists(cls.test_db):
            os.remove(cls.test_db)
        
        # Monkeypatch DATABASE
        cls.original_db = database.database.DATABASE
        database.database.DATABASE = cls.test_db
        
        # Create schema
        create_database()
        
        # Add test data using repository
        repo = ListingRepository(cls.test_db)
        listing = Listing(
            listing_id="test1",
            title="Organic Shampoo Bar",
            description="Ingredients: Sodium Cocoyl Isethionate, Water, Argan Oil",
            price=15.0,
            shop="GreenShop",
            rating=5.0,
            review_count=10
        )
        repo.save(listing)
        repo.close()

    @classmethod
    def tearDownClass(cls):
        database.database.DATABASE = cls.original_db
        if os.path.exists(cls.test_db):
            try:
                os.remove(cls.test_db)
            except PermissionError:
                pass # Might happen if connections are still closing

    def test_market_analyzer_integration(self):
        repo = ListingRepository(self.test_db)
        try:
            analyzer = MarketAnalyzer(repo)
            result = analyzer.analyze("shampoo")
            
            self.assertTrue(result.success)
            self.assertEqual(result.rows_scanned, 1)
            self.assertEqual(result.data['listing_count'], 1)
            self.assertEqual(result.data['average_price'], 15.0)
            self.assertEqual(result.evidence['listings_analyzed'], 1)
        finally:
            repo.close()

    def test_ingredient_analyzer_integration(self):
        repo = ListingRepository(self.test_db)
        try:
            analyzer = IngredientAnalyzer(repo)
            result = analyzer.analyze("shampoo")
            
            if not result.success:
                print(f"Analyzer failed: {result.message}")
                print(f"Evidence: {result.evidence}")
            
            self.assertTrue(result.success)
            self.assertGreaterEqual(result.rows_scanned, 1) # Depends on successful extraction
            self.assertIn('Sodium Cocoyl Isethionate', [f[0] for f in result.data['frequency']])
        finally:
            repo.close()

if __name__ == '__main__':
    unittest.main()
