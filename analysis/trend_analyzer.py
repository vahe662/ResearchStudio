import logging
import time
from typing import Dict, Any, List
from collections import Counter
from analysis.analysis_result import AnalysisResult

LOGGER = logging.getLogger(__name__)

class TrendAnalyzer:
    """Analyzes market trends and seasonality for Research Studio."""

    def __init__(self, listing_repository):
        self.listing_repository = listing_repository

    def analyze(self, search_text: str = "") -> AnalysisResult:
        """Identify seasonal products and demand changes."""
        start_time = time.time()
        data = self.listing_repository.get_trend_data(search_text)
        
        execution_time_ms = (time.time() - start_time) * 1000
        total_rows = sum(d['count'] for d in data)

        if total_rows < 50:
            return AnalysisResult(
                success=False,
                analyzer_name="Trend Analyzer",
                intent="trends",
                confidence="low",
                rows_scanned=total_rows,
                execution_time_ms=execution_time_ms,
                evidence={"data_source": "Etsy Listing Database"},
                repository_methods=["get_trend_data"],
                message=f"Insufficient data for analysis ({total_rows} listings found, minimum 50 required)."
            )

        seasonal_keywords = {
            "christmas": ["christmas", "xmas", "holiday", "santa", "winter"],
            "halloween": ["halloween", "spooky", "fall", "autumn"],
            "summer": ["summer", "beach", "sun", "vacation"],
            "spring": ["spring", "easter", "bloom"]
        }
        
        season_counts = Counter()
        for d in data:
            for title in d.get('titles', []):
                t_low = title.lower()
                for season, keywords in seasonal_keywords.items():
                    if any(k in t_low for k in keywords):
                        season_counts[season] += 1
        
        # Demand estimation (using review counts)
        total_reviews = sum(d['review_count'] or 0 for d in data)
        avg_reviews = total_reviews / total_rows if total_rows else 0
        
        # Confidence scoring
        confidence = "low"
        if total_rows > 200:
            confidence = "high"
        elif total_rows > 50:
            confidence = "medium"

        result_data = {
            "seasonal_distribution": dict(season_counts),
            "top_season": season_counts.most_common(1)[0][0] if season_counts else "None",
            "demand_score": min(100, int(avg_reviews / 10)),
            "holiday_trends": [s for s, c in season_counts.items() if c > total_rows * 0.1],
            "monthly_counts": {d['month']: d['count'] for d in data},
            "monthly_avg_prices": {d['month']: round(d['avg_price'], 2) for d in data if d['avg_price']}
        }

        return AnalysisResult(
            success=True,
            analyzer_name="Trend Analyzer",
            intent="trends",
            confidence=confidence,
            rows_scanned=total_rows,
            execution_time_ms=execution_time_ms,
            evidence={
                "listings_analyzed": total_rows,
                "total_reviews_analyzed": total_reviews,
                "data_source": "Etsy Listing Database"
            },
            repository_methods=["get_trend_data"],
            data=result_data
        )
