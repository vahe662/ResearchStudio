"""Intent classification for local Research Studio questions.

The analyzer deliberately uses deterministic rules instead of another model so
that database access stays predictable, testable, and entirely local.
"""

import re
from dataclasses import dataclass
from typing import FrozenSet, Tuple


from services.ai.query_preprocessor import QueryPreprocessor


@dataclass(frozen=True)
class IntentAnalysis:
    """The local-research route selected for an assistant question."""

    intent: str
    search_terms: str
    interpreted_query: str
    internet_research_requested: bool

    @property
    def allow_internet_research(self) -> bool:
        """Expose the explicit opt-in needed by future web-enabled providers."""
        return self.internet_research_requested


class IntentAnalyzer:
    """Classify questions into the Research Studio data domains."""

    LISTINGS = "listings"
    SHOPS = "shops"
    INGREDIENTS = "ingredients"
    INGREDIENT_RELATIONSHIP = "IngredientRelationship"
    SUPPLIERS = "suppliers"
    ANALYTICS = "analytics"
    PRICING = "pricing"
    TRENDS = "trends"
    REVIEWS = "reviews"
    INVENTORY = "inventory"
    PROJECTS = "projects"
    SYSTEM = "system"

    _INTERNET_PHRASES: Tuple[str, ...] = (
        "browse the internet",
        "google it",
        "internet research",
        "look online",
        "research online",
        "search online",
        "search the web",
        "web research",
    )
    _PROJECT_TERMS: Tuple[str, ...] = ("project", "projects", "roadmap")
    _INVENTORY_TERMS: Tuple[str, ...] = (
        "inventory", "in stock", "on hand", "stock level", "stock levels",
    )
    _SUPPLIER_TERMS: Tuple[str, ...] = (
        "cheapest", "supplier", "suppliers", "sourcing", "vendor", "vendors",
        "where can i buy", "where to buy",
    )
    _INGREDIENT_TERMS: Tuple[str, ...] = (
        "btms", "cetyl", "inci", "ingredient", "ingredients", "panthenol",
        "protein", "sci", "surfactant",
    )
    _LISTING_TERMS: Tuple[str, ...] = (
        "best seller", "best selling", "bestseller", "listing", "listings",
        "product", "products", "selling",
    )
    _SHOP_TERMS: Tuple[str, ...] = ("seller", "sellers", "shop", "shops", "store", "stores")
    _REVIEW_TERMS: Tuple[str, ...] = ("rating", "ratings", "review", "reviews")
    _TREND_TERMS: Tuple[str, ...] = ("demand", "seasonal", "trend", "trends", "trending")
    _ANALYTICS_TERMS: Tuple[str, ...] = (
        "analysis", "analytics", "competition", "keyword", "keywords", "market", "opportunity",
    )
    _PRICING_TERMS: Tuple[str, ...] = (
        "cost", "costs", "expensive", "margin", "price", "prices", "pricing", "profit",
    )
    _SEARCH_STOP_WORDS: FrozenSet[str] = frozenset({
        "a", "about", "an", "and", "appear", "are", "best", "can", "cost", "costs", "do", "find", "for",
        "from", "how", "i", "in", "ingredient", "ingredients", "internet", "is", "it", "list", "listing",
        "listings", "market", "me", "most", "of", "often", "on", "online", "price", "prices", "project", "projects",
        "research", "review", "reviews", "seller", "sellers", "shop", "shops", "show", "stock", "stored",
        "supplier", "suppliers", "tell", "the", "to", "trend", "trends", "using", "vendor", "vendors", "web", "what",
        "which", "who", "with", "would", "you", "your", "best", "selling", "cheapest", "keyword",
        "keywords", "analytics", "analysis", "rating", "ratings", "inventory", "buy", "where", "many", "exist",
    })

    def __init__(self):
        self.preprocessor = QueryPreprocessor()

    def analyze(self, question: str) -> IntentAnalysis:
        """Return the most specific local data domain for *question*."""
        normalized_question = self._normalize(question)
        intent = self._detect_intent(normalized_question)
        
        raw_search_terms = self._extract_search_terms(normalized_question)
        processed_search_terms = self.preprocessor.preprocess(raw_search_terms)
        
        return IntentAnalysis(
            intent=intent,
            search_terms=processed_search_terms,
            interpreted_query=self.preprocessor.get_debug_info(raw_search_terms, processed_search_terms),
            internet_research_requested=self._requests_internet_research(normalized_question),
        )

    def _detect_intent(self, question: str) -> str:
        # 1. Explicit System Questions (High Priority)
        if self._contains_any(question, ("database", "status", "health", "system", "version", "last scrape", "provider", "model")):
            return self.SYSTEM

        # 2. General projects/inventory/suppliers
        if self._contains_any(question, self._PROJECT_TERMS):
            return self.PROJECTS
        if self._contains_any(question, self._INVENTORY_TERMS):
            return self.INVENTORY
        if self._contains_any(question, self._SUPPLIER_TERMS):
            return self.SUPPLIERS

        # 3. Ingredients
        has_listing_signal = self._contains_any(question, self._LISTING_TERMS)
        if has_listing_signal and self._contains_any(question, self._INGREDIENT_TERMS):
            return self.LISTINGS
        if (self._contains_any(question, ("appear", "often", "with", "relationship", "companion"))) and \
           self._contains_any(question, self._INGREDIENT_TERMS):
            return self.INGREDIENT_RELATIONSHIP
        if self._contains_any(question, self._INGREDIENT_TERMS):
            return self.INGREDIENTS

        # 4. System-wide counts (only if no specific focus like "shampoo" exists)
        if self._contains_any(question, ("how many", "exist", "stored", "total")):
            if not self._extract_search_terms(question):
                return self.SYSTEM

        # 5. Market Analysis
        if self._contains_any(question, self._SHOP_TERMS):
            return self.SHOPS
        if self._contains_any(question, self._REVIEW_TERMS):
            return self.REVIEWS
        if self._contains_any(question, self._TREND_TERMS):
            return self.TRENDS
        if self._contains_any(question, self._ANALYTICS_TERMS):
            return self.ANALYTICS
        if self._contains_any(question, self._PRICING_TERMS):
            return self.PRICING

        return self.LISTINGS

    def _requests_internet_research(self, question: str) -> bool:
        return self._contains_any(question, self._INTERNET_PHRASES)

    @classmethod
    def _extract_search_terms(cls, question: str) -> str:
        tokens = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", question)
        return " ".join(token for token in tokens if token not in cls._SEARCH_STOP_WORDS)

    @staticmethod
    def _contains_any(question: str, phrases: Tuple[str, ...]) -> bool:
        return any(phrase in question for phrase in phrases)

    @staticmethod
    def _normalize(question: str) -> str:
        return " ".join((question or "").casefold().split())
