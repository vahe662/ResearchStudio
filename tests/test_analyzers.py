import unittest
import time
from unittest.mock import MagicMock
from analysis.market_analyzer import MarketAnalyzer
from analysis.pricing_analyzer import PricingAnalyzer
from analysis.ingredient_analyzer import IngredientAnalyzer
from analysis.supplier_analyzer import SupplierAnalyzer
from analysis.trend_analyzer import TrendAnalyzer
from analysis.opportunity_engine import OpportunityEngine
from analysis.system_analyzer import SystemAnalyzer
from analysis.analysis_result import AnalysisResult

class TestAnalyzers(unittest.TestCase):
    def setUp(self):
        self.listing_repo = MagicMock()
        self.supplier_repo = MagicMock()
        self.ingredient_repo = MagicMock()
        self.settings_service = MagicMock()
        self.ai_provider = MagicMock()

    def test_market_analyzer(self):
        analyzer = MarketAnalyzer(self.listing_repo)
        self.listing_repo.get_market_metrics.return_value = {
            'listing_count': 100,
            'shop_count': 10,
            'average_price': 25.5,
            'min_price': 10.0,
            'max_price': 50.0,
            'average_rating': 4.5,
            'total_reviews': 1000
        }
        self.listing_repo.get_prices.return_value = [10.0, 25.0, 50.0] * 34 # Over 100 prices
        self.listing_repo.get_ingredient_market_data.return_value = [{'name': 'Oil', 'listing_count': 50}]
        
        result = analyzer.analyze("shampoo")
        self.assertTrue(result.success)
        self.assertEqual(result.analyzer_name, "Market Analyzer")
        self.assertEqual(result.rows_scanned, 100)
        self.assertEqual(result.confidence, "medium") # 50-200 is medium
        self.assertEqual(result.data['average_price'], 25.5)
        self.assertEqual(result.evidence['listings_analyzed'], 100)
        self.assertEqual(result.evidence['shops_analyzed'], 10)
        self.assertIn("get_market_metrics", result.repository_methods)

    def test_pricing_analyzer(self):
        analyzer = PricingAnalyzer(self.listing_repo)
        mock_data = []
        for i in range(100):
            mock_data.append({'title': f'Product {i}', 'category': 'Cat1', 'price': 10.0 + i, 'shop': f'Shop {i%10}'})
        
        self.listing_repo.get_pricing_data.return_value = mock_data
        result = analyzer.analyze("soap")
        self.assertTrue(result.success)
        self.assertEqual(result.analyzer_name, "Pricing Analyzer")
        self.assertEqual(result.rows_scanned, 100)
        self.assertEqual(result.data['price_ranges']['min'], 10.0)
        self.assertEqual(result.data['price_ranges']['max'], 109.0)
        self.assertEqual(result.evidence['listings_analyzed'], 100)
        self.assertEqual(result.evidence['shops_analyzed'], 10)

    def test_ingredient_analyzer(self):
        analyzer = IngredientAnalyzer(self.listing_repo)
        self.listing_repo.get_market_metrics.return_value = {'listing_count': 100, 'shop_count': 20}
        self.listing_repo.get_ingredient_market_data.return_value = [
            {'name': 'Water', 'listing_count': 80, 'total_reviews': 800, 'average_rating': 4.8, 'average_price': 5.0, 'bestseller_count': 5, 'etsy_pick_count': 2, 'shop_count': 15},
            {'name': 'Soap', 'listing_count': 60, 'total_reviews': 600, 'average_rating': 4.5, 'average_price': 10.0, 'bestseller_count': 3, 'etsy_pick_count': 1, 'shop_count': 10}
        ]
        self.listing_repo.get_cooccurrences.return_value = []
        
        result = analyzer.analyze("cleaner")
        self.assertTrue(result.success)
        self.assertEqual(result.analyzer_name, "Ingredient Analyzer")
        self.assertEqual(result.rows_scanned, 100)
        self.assertEqual(result.evidence['listings_analyzed'], 100)
        self.assertEqual(result.evidence['ingredients_found'], 2)
        self.assertEqual(result.evidence['shops_analyzed'], 20)

    def test_supplier_analyzer(self):
        analyzer = SupplierAnalyzer(self.supplier_repo)
        self.supplier_repo.get_all_detailed_products.return_value = [
            {'supplier_name': 'Sup1', 'product_name': 'Ing1', 'price': 5.0, 'package_size': '1kg'},
            {'supplier_name': 'Sup2', 'product_name': 'Ing1', 'price': 6.0, 'package_size': '1kg'}
        ]
        result = analyzer.analyze("Ing1")
        self.assertTrue(result.success)
        self.assertEqual(result.analyzer_name, "Supplier Analyzer")
        self.assertEqual(result.rows_scanned, 2)
        self.assertEqual(result.evidence['unique_suppliers_analyzed'], 2)

    def test_trend_analyzer(self):
        analyzer = TrendAnalyzer(self.listing_repo)
        mock_trends = []
        for i in range(100):
             mock_trends.append({'month': '2023-12', 'count': 1, 'avg_price': 10.0, 'titles': ['Christmas Soap'], 'review_count': 5})
        
        self.listing_repo.get_trend_data.return_value = mock_trends
        result = analyzer.analyze("gift")
        self.assertTrue(result.success)
        self.assertEqual(result.analyzer_name, "Trend Analyzer")
        self.assertEqual(result.rows_scanned, 100)
        self.assertEqual(result.data['top_season'], 'christmas')
        self.assertEqual(result.evidence['listings_analyzed'], 100)

    def test_opportunity_engine(self):
        market_analyzer = MarketAnalyzer(self.listing_repo)
        pricing_analyzer = PricingAnalyzer(self.listing_repo)
        trend_analyzer = TrendAnalyzer(self.listing_repo)
        engine = OpportunityEngine(market_analyzer, pricing_analyzer, trend_analyzer)
        
        self.listing_repo.get_market_metrics.return_value = {
            'listing_count': 100, 'total_reviews': 500, 'average_price': 30.0
        }
        self.listing_repo.get_prices.return_value = [30.0] * 100
        self.listing_repo.get_pricing_data.return_value = [{'price': 30.0, 'title': 'T', 'category': 'C'}] * 100
        self.listing_repo.get_trend_data.return_value = [{'month': '2023-01', 'count': 1, 'avg_price': 30.0, 'titles': ['T'], 'review_count': 5}] * 100
        self.listing_repo.get_ingredient_market_data.return_value = [{'name': 'I', 'listing_count': 50}]
        
        result = engine.calculate("new idea")
        self.assertTrue(result.success)
        self.assertEqual(result.analyzer_name, "Opportunity Engine")
        self.assertGreaterEqual(result.data['score'], 0)
        self.assertLessEqual(result.data['score'], 100)

    def test_system_analyzer(self):
        analyzer = SystemAnalyzer(self.listing_repo, self.ingredient_repo, self.supplier_repo, self.settings_service, self.ai_provider)
        self.listing_repo.get_global_stats.return_value = {
            'listing_count': 1000, 'shop_count': 50, 'last_scrape': '2023-07-25', 'ingredient_count': 5000
        }
        self.supplier_repo.get_count.return_value = 20
        self.ingredient_repo.get_count.return_value = 100
        self.settings_service.get_ai_provider.return_value = "Ollama"
        self.settings_service.get_ai_model.return_value = "llama3"
        self.ai_provider.name = "Ollama"
        
        result = analyzer.analyze()
        self.assertTrue(result.success)
        self.assertEqual(result.analyzer_name, "System Analyzer")
        self.assertEqual(result.data['listing_count'], 1000)
        self.assertEqual(result.data['ai_provider'], "Ollama")

    def test_answer_formatter(self):
        from context.answer_formatter import AnswerFormatter
        result = AnalysisResult(
            success=True,
            analyzer_name="Test Analyzer",
            intent="test",
            confidence="high",
            rows_scanned=10,
            execution_time_ms=5.0,
            evidence={"item_count": 10},
            data={"summary": "all good"}
        )
        
        context = AnswerFormatter.format_context_for_llm([result])
        self.assertIn("--- Test Analyzer ---", context)
        self.assertIn("Confidence: HIGH", context)
        self.assertIn("Item Count: 10", context)
        
        ui_answer = AnswerFormatter.format_ui_answer("Hello", [result])
        self.assertIn("Hello", ui_answer)
        self.assertIn("RESEARCH STUDIO EVIDENCE", ui_answer)
        self.assertIn("Test Analyzer", ui_answer)

    def test_determinism(self):
        # Verify that multiple calls produce identical results for same input
        analyzer = MarketAnalyzer(self.listing_repo)
        self.listing_repo.get_market_metrics.return_value = {'listing_count': 10}
        self.listing_repo.get_prices.return_value = [10.0, 20.0]
        
        res1 = analyzer.analyze("soap")
        res2 = analyzer.analyze("soap")
        
        # execution_time_ms will differ, so we ignore it
        res1.execution_time_ms = 0
        res2.execution_time_ms = 0
        self.assertEqual(res1.to_dict(), res2.to_dict())

if __name__ == '__main__':
    unittest.main()
