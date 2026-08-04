import logging
import time
from typing import Dict, Any
from analysis.analysis_result import AnalysisResult

LOGGER = logging.getLogger(__name__)

class OpportunityEngine:
    """Calculates market opportunity scores for Research Studio."""

    def __init__(self, market_analyzer, pricing_analyzer, trend_analyzer):
        self.market_analyzer = market_analyzer
        self.pricing_analyzer = pricing_analyzer
        self.trend_analyzer = trend_analyzer

    def calculate(self, search_text: str = "", market_res=None, pricing_res=None, trends_res=None) -> AnalysisResult:
        """Produce an overall Opportunity Score (0-100)."""
        start_time = time.time()
        
        market_res = market_res or self.market_analyzer.analyze(search_text)
        pricing_res = pricing_res or self.pricing_analyzer.analyze(search_text)
        trends_res = trends_res or self.trend_analyzer.analyze(search_text)

        execution_time_ms = (time.time() - start_time) * 1000
        total_listings = market_res.data.get('listing_count', 0)

        if not market_res.success or total_listings < 50:
            return AnalysisResult(
                success=False,
                analyzer_name="Opportunity Engine",
                intent="opportunity",
                confidence="low",
                rows_scanned=total_listings,
                execution_time_ms=execution_time_ms,
                evidence={"message": "Insufficient market data for calculation."},
                repository_methods=["market_analyzer.analyze", "pricing_analyzer.analyze", "trend_analyzer.analyze"],
                message=f"Insufficient data for opportunity calculation ({total_listings} listings found, minimum 50 required)."
            )

        market = market_res.data
        pricing = pricing_res.data
        trends = trends_res.data

        # 1. Competition Factor (30%) - Lower is better
        # competition_score in market is 0-100 (higher = more competition)
        comp_score = market.get('competition_score', 50)
        comp_contribution = (100 - comp_score) * 0.3

        # 2. Price Factor (20%) - Higher avg price = better potential margins
        avg_price = market.get('average_price', 0)
        price_contribution = min(20, (avg_price / 50) * 20)

        # 3. Review/Entry Factor (20%) - Lower average reviews = easier to compete
        avg_reviews = market.get('total_reviews', 0) / market.get('listing_count', 1)
        entry_contribution = max(0, 20 - (avg_reviews / 20))

        # 4. Demand/Trend Factor (30%) - Higher demand = better opportunity
        demand_score = trends.get('demand_score', 50)
        demand_contribution = (demand_score / 100) * 30

        total_score = int(comp_contribution + price_contribution + entry_contribution + demand_contribution)
        total_score = min(100, max(0, total_score))

        # Combined confidence
        market_conf = market_res.confidence
        trend_conf = trends_res.confidence
        
        confidence = "low"
        if market_conf == "high" and trend_conf == "high":
            confidence = "high"
        elif market_conf != "low":
            confidence = "medium"

        result_data = {
            "score": total_score,
            "factors": {
                "competition": round(comp_contribution, 1),
                "price_potential": round(price_contribution, 1),
                "market_entry": round(entry_contribution, 1),
                "demand": round(demand_contribution, 1)
            },
            "market_size": market.get('listing_count', 0)
        }

        return AnalysisResult(
            success=True,
            analyzer_name="Opportunity Engine",
            intent="opportunity",
            confidence=confidence,
            rows_scanned=market.get('listing_count', 0),
            execution_time_ms=(time.time() - start_time) * 1000,
            evidence={
                "market_confidence": market_conf,
                "trend_confidence": trend_conf,
                "data_points": market.get('listing_count', 0)
            },
            repository_methods=["market_analyzer.analyze", "pricing_analyzer.analyze", "trend_analyzer.analyze"],
            data=result_data
        )
