"""Orchestrates bounded context construction for the Research Studio Assistant."""

import json
import logging
from typing import Any, Dict, List, Optional

from services.ai.intent_analyzer import IntentAnalysis, IntentAnalyzer
from services.ai.market_analyzer import MarketAnalyzer

LOGGER = logging.getLogger(__name__)


class BusinessContextBuilder:
    """Builds compact, intent-specific context from Research Studio data."""

    MAX_RECORDS = 10

    def __init__(
            self,
            listing_repository,
            shop_repository,
            ingredient_repository,
            supplier_repository,
            market_analyzer: MarketAnalyzer,
            intent_analyzer: Optional[IntentAnalyzer] = None,
            project_repository=None,
    ):
        self.listing_repository = listing_repository
        self.shop_repository = shop_repository
        self.ingredient_repository = ingredient_repository
        self.supplier_repository = supplier_repository
        self.market_analyzer = market_analyzer
        self.intent_analyzer = intent_analyzer or IntentAnalyzer()
        self.project_repository = project_repository
        self.search_results = []

    def set_search_results(self, listings):
        """Keep the existing UI integration point without widening AI context."""
        self.search_results = list(listings or [])

    def build(self, question: str) -> str:
        """Produce a formatted research brief for the AI model."""
        analysis = self.intent_analyzer.analyze(question)
        LOGGER.info("Building context for: %s (Intent: %s)", question, analysis.intent)

        # 1. Broad Market Intelligence (The bounded analytics layer)
        market_data = self.market_analyzer.analyze(analysis.search_terms)

        # 2. Specific Record Evidence
        records = self._gather_records(analysis)

        # 3. Format everything for the prompt
        return self._format_brief(analysis, market_data, records)

    def _gather_records(self, analysis: IntentAnalysis) -> Dict[str, List[Dict[str, Any]]]:
        """Fetch a small set of the most relevant records for the prompt."""
        records = {}

        if analysis.intent in (IntentAnalyzer.LISTINGS, IntentAnalyzer.PRICING, IntentAnalyzer.REVIEWS, IntentAnalyzer.TRENDS, IntentAnalyzer.ANALYTICS):
            listings = self.listing_repository.search_for_context(analysis.search_terms, limit=self.MAX_RECORDS)
            records["listings"] = [self._listing_record(l) for l in listings]

        elif analysis.intent == IntentAnalyzer.SHOPS:
            shops = self.shop_repository.get_all(analysis.search_terms, limit=self.MAX_RECORDS)
            records["shops"] = [dict(s) for s in shops]

        elif analysis.intent == IntentAnalyzer.INGREDIENTS:
            ingredients = self.ingredient_repository.get_all(analysis.search_terms, limit=self.MAX_RECORDS)
            records["ingredients"] = [dict(i) for i in ingredients]
        
        elif analysis.intent == IntentAnalyzer.SUPPLIERS:
            # We don't have a specialized search here yet, so we get summaries
            suppliers = self.supplier_repository.get_supplier_summaries(limit=self.MAX_RECORDS)
            records["suppliers"] = [dict(s) for s in suppliers]
        
        elif analysis.intent == IntentAnalyzer.PROJECTS:
            projects = self.project_repository.search(analysis.search_terms, limit=self.MAX_RECORDS)
            records["projects"] = [dict(p) for p in projects]

        return records

    def _format_brief(self, analysis: IntentAnalysis, market_data: Dict[str, Any], records: Dict[str, List[Dict[str, Any]]]) -> str:
        """Assemble the brief into a concise, readable string for the AI."""
        lines = [
            "### LOCAL RESEARCH CONTEXT ###",
            f"Question Intent: {analysis.intent.upper()}",
            f"Search Focus: {analysis.search_terms if analysis.search_terms else 'General Market'}",
            "",
            "--- MARKET ANALYSIS ---"
        ]

        broad = market_data.get("broad_metrics", {})
        if broad.get("listing_count", 0) > 0:
            lines.extend([
                f"Scope: {broad['listing_count']} relevant listings analyzed in total.",
                f"Price Range: ${broad['min_price']:,.2f} - ${broad['max_price']:,.2f} (Avg: ${broad['average_price']:,.2f})",
                f"Market Rating: {broad['average_rating']:.2f} stars",
                f"Total Reviews in Scope: {broad['total_reviews']:,}"
            ])
        else:
            lines.append("No market-wide statistical data available for this specific scope.")

        qualitative = market_data.get("qualitative_analysis", {})
        if qualitative.get("top_keywords"):
            keywords = ", ".join([k["keyword"] for k in qualitative["top_keywords"][:10]])
            lines.append(f"Top Market Keywords: {keywords}")

        if qualitative.get("top_ingredients"):
            ingredients = ", ".join([i["name"] for i in qualitative["top_ingredients"][:8]])
            lines.append(f"Common Ingredients: {ingredients}")

        if records:
            lines.extend(["", "--- SPECIFIC RECORD EVIDENCE ---"])
            for record_type, items in records.items():
                if not items: continue
                lines.append(f"Relevant {record_type.replace('_', ' ').title()}:")
                for item in items:
                    lines.append(f"- {json.dumps(item, ensure_ascii=False)}")

        lines.append("### END OF CONTEXT ###")
        return "\n".join(lines)

    @staticmethod
    def _listing_record(listing):
        """Compact representation of a listing for AI consumption."""
        return {
            "title": listing.title,
            "shop": listing.shop,
            "price": listing.price,
            "rating": listing.rating,
            "reviews": listing.review_count,
            "bestseller": bool(listing.bestseller)
        }
