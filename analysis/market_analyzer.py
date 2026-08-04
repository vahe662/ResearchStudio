import logging
import statistics
import time
from typing import Dict, Any
from analysis.analysis_result import AnalysisResult

LOGGER = logging.getLogger(__name__)

class MarketAnalyzer:
    """Provides market statistics and intelligence for the Research Studio."""

    def __init__(self, listing_repository):
        self.listing_repository = listing_repository

    def analyze(self, search_text: str = "") -> AnalysisResult:
        """Calculate high-level market statistics for a given search."""
        try:
            start_time = time.time()
            metrics = self.listing_repository.get_market_metrics(search_text)
            prices = self.listing_repository.get_prices(search_text)
            top_ingredients = self.listing_repository.get_ingredient_market_data(search_text)[:10]
            
            listing_count = metrics.get('listing_count', 0)
            total_reviews = metrics.get('total_reviews', 0)
            shop_count = metrics.get('shop_count', 0)
            
            execution_time_ms = (time.time() - start_time) * 1000

            LOGGER.info(f"Market Analysis for '{search_text}': found {listing_count} listings, {shop_count} shops, {total_reviews} reviews.")

            min_listings_for_analysis = 1
            if listing_count < min_listings_for_analysis:
                return AnalysisResult(
                    success=False,
                    analyzer_name="Market Analyzer",
                    intent="market_analysis",
                    confidence="low",
                    rows_scanned=listing_count,
                    execution_time_ms=execution_time_ms,
                    evidence={"data_source": "Etsy Listing Database", "search_text": search_text},
                    repository_methods=["get_market_metrics"],
                    message=(
                        "Insufficient data for analysis "
                        f"({listing_count} listings found, minimum {min_listings_for_analysis} required)."
                    ),
                )

            median_price = statistics.median(prices) if prices else 0.0
            
            # Confidence scoring
            confidence = "low"
            if listing_count > 200:
                confidence = "high"
            elif listing_count > 50:
                confidence = "medium"

            data = {
                "listing_count": listing_count,
                "shop_count": shop_count,
                "average_price": round(metrics.get('average_price', 0.0), 2),
                "median_price": round(median_price, 2),
                "min_price": min(prices) if prices else 0.0,
                "max_price": max(prices) if prices else 0.0,
                "avg_rating": round(metrics.get('average_rating', 0.0), 2),
                "total_reviews": total_reviews,
                "top_ingredients": top_ingredients,
                "competition_score": self._calculate_competition(listing_count, total_reviews)
            }
            return AnalysisResult(
                success=True,
                analyzer_name="Market Analyzer",
                intent="market_analysis",
                confidence=confidence,
                rows_scanned=listing_count,
                execution_time_ms=execution_time_ms,
                evidence={
                    "listings_analyzed": listing_count,
                    "shops_analyzed": shop_count,
                    "total_reviews_analyzed": total_reviews,
                    "average_rating": round(metrics.get('average_rating', 0.0), 2),
                    "data_source": "Etsy Listing Database",
                    "search_text": search_text
                },
                repository_methods=["get_market_metrics", "get_prices", "get_ingredient_market_data"],
                data=data
            )
        except Exception as e:
            LOGGER.error(f"Error in MarketAnalyzer.analyze: {e}")
            raise

    def _calculate_competition(self, listing_count: int, total_reviews: int) -> int:
        """Calculate a competition score from 0-100."""
        if listing_count == 0:
            return 0
            
        # Weighted score: listing volume and review density
        # More listings = more competition
        # More reviews = more established competitors
        
        # Logarithmic scaling for listing count (0 to 50 points)
        import math
        volume_score = min(50, math.log10(listing_count + 1) * 20)
        
        # Review score (0 to 50 points)
        review_score = min(50, (total_reviews / (listing_count * 100)) * 50 if listing_count > 0 else 0)
        
        return int(min(100, volume_score + review_score))
