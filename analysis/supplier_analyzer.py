import logging
import time
from typing import Dict, Any, List
from collections import defaultdict
from analysis.analysis_result import AnalysisResult

LOGGER = logging.getLogger(__name__)

class SupplierAnalyzer:
    """Analyzes supplier data and costs for Research Studio."""

    def __init__(self, supplier_repository):
        self.supplier_repository = supplier_repository

    def analyze(self, search_text: str = "") -> AnalysisResult:
        """Compare suppliers and calculate average costs."""
        start_time = time.time()
        products = self.supplier_repository.get_all_detailed_products(search_text)
        
        execution_time_ms = (time.time() - start_time) * 1000

        if not products:
            return AnalysisResult(
                success=False,
                analyzer_name="Supplier Analyzer",
                intent="suppliers",
                confidence="low",
                rows_scanned=0,
                execution_time_ms=execution_time_ms,
                evidence={"data_source": "Supplier Catalog Database"},
                repository_methods=["get_all_detailed_products"],
                message="No supplier data found for search."
            )

        # Supplier comparisons
        supplier_data = defaultdict(list)
        product_costs = defaultdict(list)
        shop_count = set()
        
        for p in products:
            s_name = p['supplier_name']
            price = p['price']
            if price and price > 0:
                supplier_data[s_name].append(price)
                product_costs[p['product_name']].append({
                    'supplier': s_name,
                    'price': price,
                    'unit': p['package_size']
                })
            shop_count.add(s_name)

        # Calculate averages and find cheapest
        supplier_metrics = []
        for s_name, prices in supplier_data.items():
            supplier_metrics.append({
                "name": s_name,
                "avg_price": round(sum(prices) / len(prices), 2),
                "min_price": round(min(prices), 2),
                "product_count": len(prices)
            })
        
        # Sort by avg_price to find cheapest suppliers
        cheapest_suppliers = sorted(supplier_metrics, key=lambda x: x['avg_price'])
        
        # Average ingredient cost (across all suppliers)
        ingredient_costs = {}
        for p_name, costs in product_costs.items():
            prices = [c['price'] for c in costs]
            ingredient_costs[p_name] = round(sum(prices) / len(prices), 2)

        # Confidence scoring
        confidence = "low"
        if len(products) > 50:
            confidence = "high"
        elif len(products) > 0:
            confidence = "medium"

        result_data = {
            "cheapest_suppliers": cheapest_suppliers[:10],
            "avg_ingredient_costs": dict(sorted(ingredient_costs.items(), key=lambda x: x[1])[:20]),
            "supplier_comparison": supplier_metrics
        }

        return AnalysisResult(
            success=True,
            analyzer_name="Supplier Analyzer",
            intent="suppliers",
            confidence=confidence,
            rows_scanned=len(products),
            execution_time_ms=execution_time_ms,
            evidence={
                "supplier_products_analyzed": len(products),
                "unique_suppliers_analyzed": len(shop_count),
                "data_source": "Supplier Catalog Database"
            },
            repository_methods=["get_all_detailed_products"],
            data=result_data
        )
