import logging
import json
import time
from collections import Counter
from typing import Dict, Any, List
from analysis.ingredient_database import INGREDIENTS
from analysis.analysis_result import AnalysisResult

LOGGER = logging.getLogger(__name__)

class IngredientAnalyzer:
    """Analyzes ingredient usage and combinations for Research Studio."""

    def __init__(self, listing_repository):
        self.listing_repository = listing_repository

    def analyze(self, search_text: str = "") -> AnalysisResult:
        """Analyze ingredient frequency, combinations, and rarity."""
        start_time = time.time()
        
        # 1. Get market metrics and efficient ingredient aggregation
        metrics = self.listing_repository.get_market_metrics(search_text)
        total_listings = metrics.get('listing_count', 0)
        ing_data = self.listing_repository.get_ingredient_market_data(search_text)
        
        execution_time_ms = (time.time() - start_time) * 1000

        min_listings_for_analysis = 1
        if total_listings < min_listings_for_analysis:
            return AnalysisResult(
                success=False,
                analyzer_name="Ingredient Analyzer",
                intent="ingredients",
                confidence="low",
                rows_scanned=total_listings,
                execution_time_ms=execution_time_ms,
                evidence={"data_source": "Etsy Listing Database"},
                repository_methods=["get_market_metrics"],
                message=(
                    "Insufficient data for analysis "
                    f"({total_listings} listings found, minimum {min_listings_for_analysis} required)."
                ),
            )

        # Rank ingredients using actual market evidence
        ranked_ingredients = []
        for ing in ing_data:
            popularity_ratio = ing['listing_count'] / total_listings
            avg_rating = ing['average_rating']
            avg_reviews = ing['total_reviews'] / ing['listing_count']
            
            # Score reflects both frequency and quality
            score = (popularity_ratio * 40) + (avg_rating * 10) + (min(avg_reviews / 10, 30))
            
            ranked_ingredients.append({
                **ing,
                "popularity": round(popularity_ratio * 100, 1),
                "market_score": round(score, 1)
            })
            
        ranked_ingredients.sort(key=lambda x: x['market_score'], reverse=True)
        
        # 3. Confidence based on database coverage
        confidence = "low"
        if total_listings > 200:
            confidence = "high"
        elif total_listings > 50:
            confidence = "medium"

        data = {
            "total_listings": total_listings,
            "unique_ingredients": len(ing_data),
            "top_ingredients": ranked_ingredients[:15],
            "frequency": [[ing['name'], ing['listing_count']] for ing in ing_data],
            "common_pairings": self.listing_repository.get_cooccurrences()[:10]
        }

        return AnalysisResult(
            success=True,
            analyzer_name="Ingredient Analyzer",
            intent="ingredients",
            confidence=confidence,
            rows_scanned=total_listings,
            execution_time_ms=execution_time_ms,
            evidence={
                "listings_analyzed": total_listings,
                "ingredients_found": len(ing_data),
                "total_reviews_analyzed": sum(ing['total_reviews'] for ing in ing_data),
                "shops_analyzed": metrics.get('shop_count', 0),
                "data_source": "Etsy Listing Database"
            },
            repository_methods=["get_market_metrics", "get_ingredient_market_data", "get_cooccurrences"],
            data=data
        )
