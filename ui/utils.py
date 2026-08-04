import logging
import time
from PySide6.QtCore import QUrl, QObject, Signal
from PySide6.QtGui import QDesktopServices
import traceback

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

logger = logging.getLogger(__name__)

class ScraperSignals(QObject):
    """Global signals for the scraper monitor."""
    log_record = Signal(dict)
    stats_updated = Signal(dict)
    crawl_started = Signal(dict)
    crawl_finished = Signal(dict)

# Global singleton instance for scraper signals
SCRAPER_SIGNALS = ScraperSignals()

class QtLoggingHandler(logging.Handler):
    """Logging handler that emits Qt signals for log records."""
    def __init__(self):
        super().__init__()
        self.setFormatter(
            logging.Formatter(
                "%(asctime)s",
                datefmt="%H:%M:%S"
            )
        )

    def emit(self, record):
        # We cannot use logger.info here because it would cause infinite recursion
        # if this handler is attached to the root logger.
        # So we use print for debugging this specific handler.
        try:
            # print(f"DEBUG: QtLoggingHandler.emit level={record.levelname} msg={record.getMessage()[:50]}")
            log_data = {
                "time": self.format(record),
                "level": record.levelname,
                "source": record.name,
                "message": record.getMessage()
            }
            # print("DEBUG: Before SCRAPER_SIGNALS.log_record.emit")
            SCRAPER_SIGNALS.log_record.emit(log_data)
            # print("DEBUG: After SCRAPER_SIGNALS.log_record.emit")
        except Exception as e:
            # print(f"DEBUG: Exception in QtLoggingHandler.emit: {e}")
            self.handleError(record)

def open_etsy_url(url=None, listing_id=None, shop_name=None):
    """
    Shared helper to open Etsy URLs in the default browser.
    Constructs URLs if only listing_id or shop_name is provided.
    """
    target_url = None
    
    if url and isinstance(url, str) and url.strip().startswith("http"):
        target_url = url.strip()
    elif listing_id:
        # listing_id could be int or str
        target_url = f"https://www.etsy.com/listing/{listing_id}"
    elif shop_name:
        # shop_name should be slug-friendly
        safe_shop = str(shop_name).strip().replace(" ", "-")
        target_url = f"https://www.etsy.com/shop/{safe_shop}"
    
    if target_url:
        logger.info(f"Opening Etsy URL: {target_url}")
        QDesktopServices.openUrl(QUrl(target_url))
    else:
        logger.warning("No valid URL, listing ID, or shop name provided to open_etsy_url")

def generate_support_zip(output_path, main_window):
    """Generates a ZIP file containing logs, stats, and diagnostics."""
    import zipfile
    import json
    import os
    import threading
    from ui.instrumentation import Instrumentation
    
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        # 1. Logs
        log_file = "research_studio.log"
        if os.path.exists(log_file):
            zf.write(log_file, "logs/research_studio.log")
        
        baseline_log = "baseline_run.log"
        if os.path.exists(baseline_log):
            zf.write(baseline_log, "logs/baseline_run.log")
            
        # 2. Settings (sanitized)
        settings = {
            "search_pages": main_window.settings_service.get_search_pages(),
            "open_on_startup": main_window.settings_service.get_open_research_on_startup(),
            "ai_provider": main_window.settings_service.get_ai_provider(),
            "ai_model": main_window.settings_service.get_ai_model(),
            "ollama_url": main_window.settings_service.get_ollama_url(),
            "dark_mode": main_window.settings_service.get_dark_mode(),
            "developer_mode": main_window.settings_service.get_developer_mode()
        }
        zf.writestr("settings.json", json.dumps(settings, indent=4))
        
        # 3. Worker State
        worker_state = {
            "active": [w.job_info.get('name', 'Unknown') for w in main_window.worker_manager.active_jobs.values()],
            "queue": [],
            "counter": main_window.worker_manager.worker_counter
        }
        zf.writestr("workers.json", json.dumps(worker_state, indent=4))
        
        # 4. Thread Dump
        threads = []
        for t in threading.enumerate():
            threads.append({
                "name": t.name,
                "id": t.ident,
                "daemon": t.daemon,
                "alive": t.is_alive()
            })
        zf.writestr("threads.json", json.dumps(threads, indent=4))
        
        # 5. Memory & System Report
        if PSUTIL_AVAILABLE:
            try:
                process = psutil.Process(os.getpid())
                system_report = {
                    "memory_mb": process.memory_info().rss / (1024 * 1024),
                    "cpu_percent": process.cpu_percent(),
                    "uptime_sec": time.time() - process.create_time(),
                    "connections": len(process.connections()),
                    "threads": len(process.threads())
                }
                zf.writestr("system_report.json", json.dumps(system_report, indent=4))
            except Exception as e:
                logger.error(f"Failed to generate system report: {e}")
        else:
            zf.writestr("system_report.json", json.dumps({"status": "psutil not available"}, indent=4))
        
        # 6. Instrumentation Data
        instrumentation_data = {
            "events": Instrumentation.events,
            "errors": Instrumentation.errors,
            "timings": Instrumentation.timings,
            "pipeline": Instrumentation.pipeline_stages,
            "scraper_stats": Instrumentation.scraper_stats,
            "hydration_stats": Instrumentation.hydration_stats,
            "ai_requests": Instrumentation.ai_requests,
            "sql_queries": Instrumentation.sql_queries,
            "cache_stats": Instrumentation.cache_stats
        }
        zf.writestr("instrumentation.json", json.dumps(instrumentation_data, indent=4, default=str))
        
        # 7. Database Statistics
        db_path = main_window.service.repository.database_path
        db_stats = {
            "size_mb": os.path.getsize(db_path) / (1024 * 1024) if os.path.exists(db_path) else 0,
            "listing_count": main_window.service.repository.count(),
            "path": db_path
        }
        zf.writestr("database_stats.json", json.dumps(db_stats, indent=4))
        
        # 8. Version Info
        zf.writestr("version.json", json.dumps({
            "app_version": "1.2.0-prod",
            "pyside6_version": "6.x",
            "python_version": os.sys.version
        }, indent=4))
