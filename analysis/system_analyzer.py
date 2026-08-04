import logging
import time
import os
from typing import Dict, Any
from analysis.analysis_result import AnalysisResult
from database.database import DATABASE

LOGGER = logging.getLogger(__name__)

class SystemAnalyzer:
    """Answers questions about Research Studio system state and health."""

    def __init__(self, listing_repository, ingredient_repository, supplier_repository, settings_service, ai_provider):
        self.listing_repository = listing_repository
        self.ingredient_repository = ingredient_repository
        self.supplier_repository = supplier_repository
        self.settings_service = settings_service
        self.ai_provider = ai_provider

    def analyze(self, search_text: str = "") -> AnalysisResult:
        """Collect system-wide health and statistics."""
        start_time = time.time()
        
        # 1. Database Stats
        db_stats = self.listing_repository.get_global_stats()
        supplier_count = self.supplier_repository.get_count()
        ingredient_master_count = self.ingredient_repository.get_count()
        
        db_size_mb = 0
        if os.path.exists(DATABASE):
            db_size_mb = os.path.getsize(DATABASE) / (1024 * 1024)
        
        # 2. AI Status
        ai_provider_name = self.settings_service.get_ai_provider()
        ai_model = self.settings_service.get_ai_model()
        
        # 3. Health checks
        db_status = "Healthy" if os.path.exists(DATABASE) else "Disconnected"
        ai_status = "Connected" if self.ai_provider else "Not Configured"
        
        # Ingredient index status
        index_status = "Up to date"
        if db_stats['listing_count'] > 0 and db_stats['ingredient_count'] == 0:
            index_status = "Needs Rebuild"
        elif db_stats['listing_count'] == 0:
            index_status = "Empty"

        # 4. Final Data Object (SystemHealthResult)
        last_scrape = db_stats.get('last_scrape')
        if not last_scrape:
            last_scrape = "Not available."

        system_health = {
            "database_status": db_status,
            "ai_status": ai_status,
            "repository_status": "Active",
            "analyzer_status": "Healthy",
            "last_update": last_scrape,
            "index_status": index_status,
            "listing_count": db_stats['listing_count'],
            "ingredient_count": db_stats['ingredient_count'],
            "shop_count": db_stats['shop_count'],
            "supplier_count": supplier_count,
            "ingredient_master_count": ingredient_master_count,
            "database_size_mb": round(db_size_mb, 2),
            "ai_provider": ai_provider_name,
            "ai_model": ai_model
        }

        execution_time_ms = (time.time() - start_time) * 1000

        return AnalysisResult(
            success=True,
            analyzer_name="System Analyzer",
            intent="system",
            confidence="high",
            rows_scanned=1,
            execution_time_ms=execution_time_ms,
            evidence={
                "listings": db_stats['listing_count'],
                "suppliers": supplier_count,
                "db_status": db_status
            },
            repository_methods=["get_global_stats", "get_count"],
            data=system_health
        )
