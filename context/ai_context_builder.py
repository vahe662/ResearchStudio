import json
import logging
from typing import Dict, Any, List

from analysis.market_analyzer import MarketAnalyzer
from analysis.pricing_analyzer import PricingAnalyzer
from analysis.ingredient_analyzer import IngredientAnalyzer
from analysis.supplier_analyzer import SupplierAnalyzer
from analysis.trend_analyzer import TrendAnalyzer
from analysis.opportunity_engine import OpportunityEngine
from analysis.system_analyzer import SystemAnalyzer
from analysis.analysis_result import AnalysisResult
from services.ai.intent_analyzer import IntentAnalyzer
from context.answer_formatter import AnswerFormatter

LOGGER = logging.getLogger(__name__)

class AIContextBuilder:
    """Orchestrates analyzers to build concise AI context."""

    def __init__(self, listing_repository, shop_repository, ingredient_repository, supplier_repository, settings_service=None, ai_provider=None):
        self.market_analyzer = MarketAnalyzer(listing_repository)
        self.pricing_analyzer = PricingAnalyzer(listing_repository)
        self.ingredient_analyzer = IngredientAnalyzer(listing_repository)
        self.supplier_analyzer = SupplierAnalyzer(supplier_repository)
        self.trend_analyzer = TrendAnalyzer(listing_repository)
        self.opportunity_engine = OpportunityEngine(self.market_analyzer, self.pricing_analyzer, self.trend_analyzer)
        self.system_analyzer = SystemAnalyzer(listing_repository, ingredient_repository, supplier_repository, settings_service, ai_provider)
        self.intent_analyzer = IntentAnalyzer()
        self.last_diagnostics = {}
        self.last_results: List[AnalysisResult] = []

    def set_search_results(self, listings):
        """Integration point for UI results (currently ignored by summarized pipeline)."""
        pass

    def build(self, question: str) -> str:
        """Collect analyzer results and format for LLM."""
        LOGGER.info(f"DEBUG: Entering AIContextBuilder.build(question='{question}')")
        try:
            analysis = self.intent_analyzer.analyze(question)
            intent = analysis.intent
            search_terms = analysis.search_terms
            
            # Always include the interpreted query in debug mode
            LOGGER.info(f"DEBUG: Interpreted Query: {analysis.interpreted_query}")

            LOGGER.info("Building context for intent: %s, search: %s", intent, search_terms)

            self.last_results = []
            
            if intent in [IntentAnalyzer.ANALYTICS, IntentAnalyzer.LISTINGS, IntentAnalyzer.SHOPS, IntentAnalyzer.REVIEWS]:
                LOGGER.info(f"DEBUG: Calling self.market_analyzer.analyze('{search_terms}')")
                market_res = self.market_analyzer.analyze(search_terms)
                self.last_results.append(market_res)
                
                # For general analytics, also include opportunity score
                if intent == IntentAnalyzer.ANALYTICS:
                    # Reuse market_res to avoid repeated repository calls
                    # We still need pricing and trends for opportunity calculation
                    LOGGER.info(f"DEBUG: Calling self.pricing_analyzer.analyze('{search_terms}')")
                    pricing_res = self.pricing_analyzer.analyze(search_terms)
                    LOGGER.info(f"DEBUG: Calling self.trend_analyzer.analyze('{search_terms}')")
                    trends_res = self.trend_analyzer.analyze(search_terms)
                    
                    LOGGER.debug("Calling self.opportunity_engine.calculate")
                    opp_res = self.opportunity_engine.calculate(search_terms, market_res=market_res, pricing_res=pricing_res, trends_res=trends_res)
                    self.last_results.append(opp_res)

            elif intent == IntentAnalyzer.PRICING:
                self.last_results.append(self.pricing_analyzer.analyze(search_terms))
                
            elif intent in [IntentAnalyzer.INGREDIENTS, IntentAnalyzer.INGREDIENT_RELATIONSHIP]:
                self.last_results.append(self.ingredient_analyzer.analyze(search_terms))
                
            elif intent == IntentAnalyzer.SUPPLIERS:
                self.last_results.append(self.supplier_analyzer.analyze(search_terms))
                
            elif intent == IntentAnalyzer.TRENDS:
                self.last_results.append(self.trend_analyzer.analyze(search_terms))

            elif intent == IntentAnalyzer.SYSTEM:
                self.last_results.append(self.system_analyzer.analyze())

            # Capture diagnostics for the first result
            if self.last_results:
                primary = self.last_results[0]
                self.last_diagnostics = {
                    "intent": intent,
                    "search_terms": search_terms,
                    "interpreted_query": analysis.interpreted_query,
                    "analyzer": primary.analyzer_name,
                    "repository_query": ", ".join(primary.repository_methods),
                    "rows_returned": primary.rows_scanned,
                    "confidence": primary.confidence,
                    "execution_time_ms": primary.execution_time_ms,
                    "evidence": primary.evidence_count
                }
                LOGGER.info("Analysis Complete: %s, Rows: %d, Time: %s", 
                            primary.analyzer_name, primary.rows_scanned, f"{primary.execution_time_ms:.2f}ms")
            else:
                LOGGER.debug("No results produced by analyzers")
                self.last_diagnostics = {
                    "intent": intent,
                    "search_terms": search_terms,
                    "interpreted_query": analysis.interpreted_query,
                    "analyzer": "NONE",
                    "repository_query": "N/A",
                    "rows_returned": 0,
                    "confidence": "low",
                    "execution_time_ms": 0,
                    "evidence": 0
                }

            header = [
                f"### MARKET INTELLIGENCE CONTEXT ###",
                f"Intent: {intent}",
                f"Focus: {search_terms if search_terms else 'General Market'}",
                ""
            ]
            
            context_body = AnswerFormatter.format_context_for_llm(self.last_results)
            
            if not context_body:
                context_body = "STATUS: No specialized analyzer matched this intent or no data found."

            footer = [
                "\n### END OF CONTEXT ###",
                "INSTRUCTIONS: Use ONLY the provided data to answer. If data is missing or confidence is low, inform the user clearly using the provided status and evidence. Do not invent facts."
            ]
            
            LOGGER.debug("Returning context")
            return "\n".join(header) + "\n" + context_body + "\n" + "\n".join(footer)
        except Exception as e:
            import traceback
            LOGGER.error(f"DEBUG: Exception in AIContextBuilder.build: {e}")
            LOGGER.error(traceback.format_exc())
            raise
