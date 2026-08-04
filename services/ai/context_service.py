"""Build bounded, database-backed context for the Research Studio Analyst."""

import json
import logging
import re
import sqlite3
from typing import Any, Dict, List, Optional

from database.database import DATABASE, connect
from database.project_repository import ProjectRepository
from services.ai.intent_analyzer import IntentAnalysis, IntentAnalyzer


LOGGER = logging.getLogger(__name__)


class BusinessContextService:
    """Build compact, intent-specific context from Research Studio data."""

    MAX_LISTINGS = 12
    MAX_RECORDS = 15

    def __init__(
            self,
            listing_repository,
            shop_repository,
            ingredient_repository,
            supplier_repository,
            analytics_service,
            intent_analyzer=None,
            project_repository=None,
    ):
        self.listing_repository = listing_repository
        self.shop_repository = shop_repository
        self.ingredient_repository = ingredient_repository
        self.supplier_repository = supplier_repository
        self.analytics_service = analytics_service
        self.intent_analyzer = intent_analyzer or IntentAnalyzer()
        self.project_repository = project_repository
        self.search_results = []

    def set_search_results(self, listings):
        """Keep the existing UI integration point without widening AI context."""
        self.search_results = list(listings or [])

    def build(self, question="", intent=None):
        """Return a structured, bounded context for a single user question."""
        analysis = self._coerce_intent(question, intent)
        LOGGER.debug("Intent detected: %s", analysis.intent)

        context = {
            "intent": analysis.intent,
            "search_terms": analysis.search_terms,
            "internet_research_requested": analysis.internet_research_requested,
            "data_available": False,
            "repositories": [],
            "rows_returned": 0,
            "research_summary": {},
            "records": {},
        }

        builders = {
            IntentAnalyzer.LISTINGS: self._build_listing_context,
            IntentAnalyzer.SHOPS: self._build_shop_context,
            IntentAnalyzer.INGREDIENTS: self._build_ingredient_context,
            IntentAnalyzer.SUPPLIERS: self._build_supplier_context,
            IntentAnalyzer.ANALYTICS: self._build_analytics_context,
            IntentAnalyzer.PRICING: self._build_pricing_context,
            IntentAnalyzer.TRENDS: self._build_trend_context,
            IntentAnalyzer.REVIEWS: self._build_review_context,
            IntentAnalyzer.INVENTORY: self._build_inventory_context,
            IntentAnalyzer.PROJECTS: self._build_project_context,
        }
        builders.get(analysis.intent, self._build_listing_context)(context, analysis)

        context_size = len(json.dumps(context, ensure_ascii=False, default=str))
        LOGGER.debug("Context size: %d characters", context_size)
        return context

    def format_for_prompt(self, context):
        """Format structured context as a concise, model-readable research brief."""
        lines = [
            "Research Summary",
            f"Intent: {str(context.get('intent', 'listings')).title()}",
            f"Local data available: {'yes' if context.get('data_available') else 'no'}",
            "Data source: Research Studio local SQLite database only.",
        ]

        search_terms = context.get("search_terms")
        if search_terms:
            lines.append(f"Search terms: {search_terms}")

        if context.get("internet_research_requested"):
            lines.append(
                "Internet research was explicitly requested. A future web-enabled "
                "provider may use it; the supplied evidence remains local database data."
            )
        else:
            lines.append("Internet research was not requested. Stay completely local.")

        summary = context.get("research_summary") or {}
        if "listings_analyzed" in summary:
            lines.extend([
                "",
                f"Listings analyzed: {summary['listings_analyzed']}",
                f"Average price: {self._format_price(summary.get('average_price'))}",
                f"Average rating: {self._format_number(summary.get('average_rating'))}",
                f"Average reviews: {self._format_number(summary.get('average_reviews'))}",
            ])
            self._append_summary_section(lines, "Top ingredients", summary.get("top_ingredients"), "name")
            self._append_summary_section(lines, "Top keywords", summary.get("top_keywords"), "keyword")
            self._append_summary_section(lines, "Top shops", summary.get("top_shops"), "shop")

        for record_type, records in (context.get("records") or {}).items():
            if not records:
                continue
            lines.extend(["", f"Relevant {record_type.replace('_', ' ').title()}:"])
            for record in records[:self.MAX_RECORDS]:
                lines.append(f"- {json.dumps(record, ensure_ascii=False, default=str)}")

        if not context.get("data_available"):
            lines.extend(["", "Relevant local records: none."])

        return "\n".join(lines)

    def _build_listing_context(self, context, analysis):
        listings = self._query_listings(context, analysis.search_terms)
        self._apply_listing_analysis(context, listings)

    def _build_pricing_context(self, context, analysis):
        if analysis.search_terms:
            listings = self._query_listings(context, analysis.search_terms)
            self._apply_listing_analysis(context, listings)
            return
        self._apply_global_analytics(context, include_price_distribution=True)

    def _build_review_context(self, context, analysis):
        listings = self._query_listings(context, analysis.search_terms)
        self._apply_listing_analysis(context, listings)

    def _build_shop_context(self, context, analysis):
        rows = self.shop_repository.get_all(analysis.search_terms, limit=self.MAX_RECORDS)
        self._record_query(context, "shop_repository", rows)

        if rows:
            context["records"]["shops"] = [self._shop_record(row) for row in rows]
            context["data_available"] = True
            return

        # Product-oriented shop questions (for example, "shops selling shampoo
        # bars") need listing evidence when no shop name matches directly.
        listings = self._query_listings(context, analysis.search_terms)
        self._apply_listing_analysis(context, listings)

    def _build_ingredient_context(self, context, analysis):
        rows = self.ingredient_repository.get_all(
            analysis.search_terms,
            limit=self.MAX_RECORDS,
        )
        self._record_query(context, "ingredient_repository", rows)
        context["records"]["ingredients"] = [self._ingredient_record(row) for row in rows]
        context["data_available"] = bool(rows)

    def _build_supplier_context(self, context, analysis):
        if analysis.search_terms:
            rows = self.supplier_repository.search_products(
                analysis.search_terms,
                limit=self.MAX_RECORDS,
            )
            record_type = "supplier_products"
        else:
            rows = self.supplier_repository.get_supplier_summaries(limit=self.MAX_RECORDS)
            record_type = "suppliers"

        self._record_query(context, "supplier_repository", rows)
        context["records"][record_type] = [dict(row) for row in rows]
        context["data_available"] = bool(rows)

    def _build_analytics_context(self, context, analysis):
        if analysis.search_terms:
            listings = self._query_listings(context, analysis.search_terms)
            self._apply_listing_analysis(context, listings)
            return
        self._apply_global_analytics(context)

    def _build_trend_context(self, context, analysis):
        if analysis.search_terms:
            listings = self._query_listings(context, analysis.search_terms)
            self._apply_listing_analysis(context, listings)
            return
        self._apply_global_analytics(context, include_price_distribution=True)

    def _build_inventory_context(self, context, analysis):
        rows = self._query_inventory(analysis.search_terms)
        self._record_query(context, "inventory SQLite query", rows)
        context["records"]["inventory"] = [dict(row) for row in rows]
        context["data_available"] = bool(rows)

    def _build_project_context(self, context, analysis):
        repository = self.project_repository or ProjectRepository(DATABASE)
        rows = repository.search(analysis.search_terms, limit=self.MAX_RECORDS)
        self._record_query(context, "project_repository", rows)
        context["records"]["projects"] = [dict(row) for row in rows]
        context["data_available"] = bool(rows)

    def _apply_listing_analysis(self, context, listings):
        LOGGER.debug("Analytics service used: summarize_listings")
        context["research_summary"] = self.analytics_service.summarize_listings(listings)
        context["records"]["listings"] = [self._listing_record(listing) for listing in listings]
        context["data_available"] = bool(listings)

    def _apply_global_analytics(self, context, include_price_distribution=False):
        LOGGER.debug("Analytics service used: summary and top_keywords")
        summary = self.analytics_service.summary()
        top_keywords = self.analytics_service.top_keywords(limit=10)
        top_shops = self.analytics_service.shop_averages(limit=5)
        context["research_summary"] = {
            "listings_analyzed": summary.get("products", 0),
            "average_price": summary.get("average_price"),
            "average_rating": summary.get("average_rating"),
            "average_reviews": (
                summary.get("total_reviews", 0) / summary["products"]
                if summary.get("products") else None
            ),
            "total_reviews": summary.get("total_reviews", 0),
            "top_ingredients": [],
            "top_keywords": [
                {"keyword": keyword, "listing_count": count}
                for keyword, count in top_keywords
            ],
            "top_shops": [
                {"shop": shop, "average_price": average_price}
                for shop, average_price in top_shops
            ],
        }
        self._record_query(context, "analytics_service", top_keywords)
        if include_price_distribution:
            distribution, quartiles = self.analytics_service.price_distribution()
            context["records"]["price_distribution"] = [
                {"price_band": label, "listing_count": count}
                for label, count in distribution
            ]
            context["records"]["price_quartiles"] = [quartiles]
        context["data_available"] = bool(summary.get("products"))

    def _query_listings(self, context, search_terms):
        listings = self.listing_repository.search_for_context(
            search_terms,
            limit=self.MAX_LISTINGS,
        )
        self._record_query(context, "listing_repository", listings)
        return listings

    def _query_inventory(self, search_text):
        search_terms = re.findall(r"[a-z0-9]+", (search_text or "").casefold())[:8]
        conditions = []
        parameters = []
        for term in search_terms:
            like = f"%{term}%"
            conditions.append("""
                (
                    LOWER(COALESCE(i.name, '')) LIKE ?
                    OR LOWER(COALESCE(s.name, '')) LIKE ?
                )
            """)
            parameters.extend([like, like])

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        connection = connect()
        connection.row_factory = sqlite3.Row
        try:
            return connection.execute(f"""
                SELECT
                    i.name,
                    i.quantity,
                    i.unit,
                    i.unit_cost,
                    s.name AS supplier_name,
                    i.updated_at
                FROM inventory_items i
                LEFT JOIN suppliers s ON s.id = i.supplier_id
                {where_clause}
                ORDER BY i.updated_at DESC, i.name COLLATE NOCASE
                LIMIT ?
            """, [*parameters, self.MAX_RECORDS]).fetchall()
        finally:
            connection.close()

    def _record_query(self, context, repository_name, rows):
        row_count = len(rows)
        context["repositories"].append({
            "name": repository_name,
            "rows_returned": row_count,
        })
        context["rows_returned"] += row_count
        LOGGER.debug("Repository queried: %s", repository_name)
        LOGGER.debug("Rows returned: %d", row_count)

    def _coerce_intent(self, question, intent):
        analysis = self.intent_analyzer.analyze(question)
        if isinstance(intent, IntentAnalysis):
            return intent
        if isinstance(intent, str) and intent:
            return IntentAnalysis(
                intent=intent,
                search_terms=analysis.search_terms,
                internet_research_requested=analysis.internet_research_requested,
            )
        return analysis

    @staticmethod
    def _listing_record(listing):
        ingredients = listing.ingredients if isinstance(listing.ingredients, list) else []
        return {
            "title": listing.title,
            "shop": listing.shop,
            "price": listing.price,
            "currency": listing.currency,
            "rating": listing.rating,
            "reviews": listing.review_count,
            "bestseller": bool(listing.bestseller),
            "etsy_pick": bool(listing.etsy_pick),
            "category": listing.category,
            "ingredients": ingredients[:10],
        }

    @staticmethod
    def _shop_record(row):
        return {
            "shop": row["shop_name"],
            "listing_count": row["product_count"],
            "average_price": row["average_price"],
            "average_rating": row["average_rating"],
            "total_reviews": row["total_reviews"],
            "lowest_price": row["lowest_price"],
            "highest_price": row["highest_price"],
        }

    @staticmethod
    def _ingredient_record(row):
        return {
            "name": row[1],
            "inci_name": row[2],
            "common_name": row[3],
            "category": row[5],
            "alias_count": row[6],
            "supplier_product_count": row[7],
        }

    @staticmethod
    def _append_summary_section(lines, title, records, key):
        if not records:
            return
        lines.extend(["", f"{title}:"])
        for record in records:
            value = record.get(key, "Unknown")
            count = record.get("listing_count")
            suffix = f" ({count} listing(s))" if count is not None else ""
            lines.append(f"- {value}{suffix}")

    @staticmethod
    def _format_price(value):
        return f"${value:,.2f}" if value is not None else "Not available"

    @staticmethod
    def _format_number(value):
        return f"{value:,.2f}" if value is not None else "Not available"
