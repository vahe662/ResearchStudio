"""High-level market intelligence for the Research Studio AI."""

import logging
from typing import Dict, Any

LOGGER = logging.getLogger(__name__)


class MarketAnalyzer:
    """Provides bounded market analysis for a specific niche or search."""

    def __init__(self, listing_repository, analytics_service):
        self.listing_repository = listing_repository
        self.analytics_service = analytics_service

    def analyze(self, search_text: str = "") -> Dict[str, Any]:
        """Produce a comprehensive market brief for a specific search.
        
        This combines high-level SQLite aggregates with detailed analysis
         of the most relevant top listings.
        """
        LOGGER.debug("Analyzing market for: %s", search_text)
        
        # 1. Get broad market stats from the full bounded set (SQLite)
        metrics = self.listing_repository.get_market_metrics(search_text)
        
        # 2. Get deeper qualitative analysis from the top 50 matches
        listings = self.listing_repository.search_for_context(search_text, limit=50)
        qualitative = self.analytics_service.summarize_listings(
            listings, 
            keyword_limit=15, 
            ingredient_limit=10, 
            shop_limit=5
        )
        
        return {
            "broad_metrics": metrics,
            "qualitative_analysis": qualitative,
            "sample_count": len(listings)
        }
