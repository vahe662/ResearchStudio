import logging
import time
from typing import Dict, Any, List
from collections import defaultdict
from analysis.analysis_result import AnalysisResult

LOGGER = logging.getLogger(__name__)

class PricingAnalyzer:
    """Analyzes pricing trends and tiers for Research Studio."""

    def __init__(self, listing_repository):
        self.listing_repository = listing_repository

    def analyze(self, search_text: str = "") -> AnalysisResult:
        """Analyze price distributions and segments."""
        start_time = time.time()
        data = self.listing_repository.get_pricing_data(search_text)
        
        execution_time_ms = (time.time() - start_time) * 1000
        total = len(data)

        if total < 50:
            return AnalysisResult(
                success=False,
                analyzer_name="Pricing Analyzer",
                intent="pricing",
                confidence="low",
                rows_scanned=total,
                execution_time_ms=execution_time_ms,
                evidence={"data_source": "Etsy Listing Database"},
                repository_methods=["get_pricing_data"],
                message=f"Insufficient data for analysis ({total} listings found, minimum 50 required)."
            )

        prices = sorted([d['price'] for d in data])
        
        # Calculate price tiers
        low_tier_bound = prices[int(total * 0.25)]
        high_tier_bound = prices[int(total * 0.75)]
        
        premium_products = [d for d in data if d['price'] >= high_tier_bound]
        low_price_products = [d for d in data if d['price'] <= low_tier_bound]
        
        # Average price by category
        cat_prices = defaultdict(list)
        shop_count = set()
        for d in data:
            if d['category']:
                cat_prices[d['category']].append(d['price'])
            if d.get('shop'):
                shop_count.add(d['shop'])
        
        avg_by_cat = {cat: round(sum(ps)/len(ps), 2) for cat, ps in cat_prices.items()}
        
        # Average price by keyword (simple extraction from titles)
        keyword_prices = defaultdict(list)
        search_words = set(search_text.lower().split())
        for d in data:
            words = set(d['title'].lower().split())
            # Focus on words that are NOT the search terms but appear in titles
            relevant_words = words - search_words
            for word in relevant_words:
                if len(word) > 3:
                    keyword_prices[word].append(d['price'])
        
        avg_by_keyword = {k: round(sum(ps)/len(ps), 2) for k, ps in keyword_prices.items() if len(ps) > 2}
        # Sort and take top 10
        top_keyword_prices = dict(sorted(avg_by_keyword.items(), key=lambda x: x[1], reverse=True)[:10])

        # Confidence scoring
        confidence = "low"
        if total > 200:
            confidence = "high"
        elif total > 50:
            confidence = "medium"

        result_data = {
            "price_ranges": {
                "min": prices[0],
                "q1": low_tier_bound,
                "median": prices[total // 2],
                "q3": high_tier_bound,
                "max": prices[-1]
            },
            "premium_count": len(premium_products),
            "low_price_count": len(low_price_products),
            "avg_by_category": avg_by_cat,
            "avg_by_keyword": top_keyword_prices
        }

        return AnalysisResult(
            success=True,
            analyzer_name="Pricing Analyzer",
            intent="pricing",
            confidence=confidence,
            rows_scanned=total,
            execution_time_ms=execution_time_ms,
            evidence={
                "listings_analyzed": total,
                "shops_analyzed": len(shop_count),
                "categories_analyzed": len(avg_by_cat),
                "data_source": "Etsy Listing Database"
            },
            repository_methods=["get_pricing_data"],
            data=result_data
        )
