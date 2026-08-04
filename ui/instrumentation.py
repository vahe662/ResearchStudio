import time
import logging
import traceback
import threading
from functools import wraps
from PySide6.QtCore import QTimer, QObject, Signal

class InstrumentationSignals(QObject):
    error_occurred = Signal(dict)

SIGNALS = InstrumentationSignals()

LOGGER = logging.getLogger("Instrumentation")

class Instrumentation:
    DEVELOPER_MODE = False
    depth = 0
    active_calls = []
    last_heartbeat = time.time()
    last_callback = "None"
    
    # Event Recording
    events = [] # Max 500
    
    # Error Tracking
    errors = []
    
    # Performance Tracking
    timings = {} # name -> list of durations
    pipeline_stages = {} # stage -> {status, duration, timestamp}
    
    # Scraper/Hydration Stats
    scraper_stats = {}
    hydration_stats = {
        "server": 0,
        "hydrated": 0,
        "merged": 0,
        "shadow": 0,
        "duplicates": 0,
        "missing_ids": 0
    }
    
    # AI Stats
    ai_requests = []
    
    # SQL Stats
    sql_queries = []
    
    # Cache Stats
    cache_stats = {
        "image": {"hits": 0, "misses": 0, "memory": 0},
        "hydration": {"hits": 0, "misses": 0, "memory": 0},
        "session": {"hits": 0, "misses": 0, "memory": 0},
        "repository": {"hits": 0, "misses": 0, "memory": 0}
    }

    # Control flags
    DISABLE_LISTING_DETAILS = False
    DISABLE_IMAGE_LOADING = False
    DISABLE_AI_DOCK = False
    DISABLE_MARKET_INTEL = False
    DISABLE_OPPORTUNITY_ENGINE = False
    DISABLE_SCRAPER_MONITOR = False
    DISABLE_AUTO_REFRESH = False
    DISABLE_TABLE_SORTING = False
    DISABLE_SELECTION_CHANGED = False
    DISABLE_CURRENT_ITEM_CHANGED = False
    DISABLE_RESIZE_TO_CONTENTS = False

    ui_updating = False
    active_updater = None

    # Search Timings
    search_timings = {}
    
    @staticmethod
    def record_search_timing(tag):
        if not Instrumentation.DEVELOPER_MODE: return
        t = time.perf_counter()
        if tag == "T0":
            Instrumentation.search_timings = {"T0": t}
            print(f"\n[TIMING] T0: Search Started")
        else:
            if "T0" in Instrumentation.search_timings:
                if tag in Instrumentation.search_timings: return # Only record first occurrence
                
                Instrumentation.search_timings[tag] = t
                elapsed = (t - Instrumentation.search_timings["T0"]) * 1000
                print(f"[TIMING] {tag}: +{elapsed:.2f} ms")
                
                if tag == "T6":
                    # Report all timings
                    print("\n" + "="*40)
                    print("SEARCH PIPELINE TIMINGS")
                    print("="*40)
                    tags = ["T0", "T1", "T2", "T3", "T4", "T5", "T6"]
                    descriptions = [
                        "Search button clicked",
                        "Search worker starts",
                        "Etsy returns first listing",
                        "Repository receives first listing",
                        "UI model receives first row",
                        "ResultsTable inserts first row",
                        "Qt repaint event"
                    ]
                    base = Instrumentation.search_timings["T0"]
                    prev = base
                    for i, tg in enumerate(tags):
                        val = Instrumentation.search_timings.get(tg)
                        if val:
                            total_offset = (val - base) * 1000
                            step_diff = (val - prev) * 1000
                            print(f"{tg}: {total_offset:8.2f} ms (+{step_diff:8.2f} ms) - {descriptions[i]}")
                            prev = val
                        else:
                            print(f"{tg}: MISSING - {descriptions[i]}")
                    print("="*40 + "\n")
                    # Instrumentation.search_timings = {} # Reset after T6 report

    @staticmethod
    def log_event(message, category="General"):
        if not Instrumentation.DEVELOPER_MODE: return
        Instrumentation.events.append({
            "time": time.time(),
            "message": message,
            "category": category
        })
        if len(Instrumentation.events) > 500:
            Instrumentation.events.pop(0)

    @staticmethod
    def log_error(exception, component="Unknown", cause="Unknown"):
        err = {
            "time": time.time(),
            "exception": str(exception),
            "stack": traceback.format_exc(),
            "component": component,
            "cause": cause
        }
        Instrumentation.errors.append(err)
        if len(Instrumentation.errors) > 100:
            Instrumentation.errors.pop(0)
        
        # Check if we should auto-capture
        if Instrumentation.DEVELOPER_MODE:
             SIGNALS.error_occurred.emit(err)

    @staticmethod
    def update_pipeline(stage, status, duration=None):
        # We always update the dict regardless of DEVELOPER_MODE
        # so that when the diagnostics dock is shown, the data is available.
        Instrumentation.pipeline_stages[stage] = {
            "status": status,
            "duration": duration,
            "time": time.time()
        }

    @staticmethod
    def reset_pipeline():
        Instrumentation.pipeline_stages = {}

    @staticmethod
    def log_sql(query, duration, success=True):
        if not Instrumentation.DEVELOPER_MODE: return
        Instrumentation.sql_queries.append({
            "query": query,
            "duration": duration,
            "success": success,
            "time": time.time()
        })
        if len(Instrumentation.sql_queries) > 200:
            Instrumentation.sql_queries.pop(0)

    @staticmethod
    def log_ai(data):
        if not Instrumentation.DEVELOPER_MODE: return
        Instrumentation.ai_requests.append(data)
        if len(Instrumentation.ai_requests) > 50:
            Instrumentation.ai_requests.pop(0)

    @staticmethod
    def record_cache_hit(cache_type):
        if not Instrumentation.DEVELOPER_MODE: return
        if cache_type in Instrumentation.cache_stats:
            Instrumentation.cache_stats[cache_type]["hits"] += 1

    @staticmethod
    def record_cache_miss(cache_type):
        if not Instrumentation.DEVELOPER_MODE: return
        if cache_type in Instrumentation.cache_stats:
            Instrumentation.cache_stats[cache_type]["misses"] += 1

    @staticmethod
    def mark_ui_update_start(owner, table):
        if Instrumentation.ui_updating:
            print(f"\nWARNING")
            print(f"Concurrent table update detected")
            print(f"Worker: {threading.current_thread().name}")
            print(f"Owner: {owner}")
            print(f"Table: {table}")
            print(f"Current Updater: {Instrumentation.active_updater}\n")
        Instrumentation.ui_updating = True
        Instrumentation.active_updater = owner

    @staticmethod
    def mark_ui_update_end():
        Instrumentation.ui_updating = False
        Instrumentation.active_updater = None

    @staticmethod
    def trace(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Check if this component is disabled
            class_name = args[0].__class__.__name__ if args else ""
            if Instrumentation.DISABLE_LISTING_DETAILS and class_name == "ListingDetailsPanel": return
            if Instrumentation.DISABLE_AI_DOCK and class_name == "AIAssistantDock": return
            if Instrumentation.DISABLE_MARKET_INTEL and class_name == "MarketIntelligenceDock": return
            if Instrumentation.DISABLE_OPPORTUNITY_ENGINE and class_name == "OpportunityEngineDock": return
            if Instrumentation.DISABLE_SCRAPER_MONITOR and class_name == "ScraperMonitorDock": return
            
            name = func.__qualname__
            
            if name in Instrumentation.active_calls:
                print(f"RECURSIVE CALL DETECTED: {name}")
                traceback.print_stack()
            
            Instrumentation.active_calls.append(name)
            Instrumentation.last_callback = name
            # indent = "  " * Instrumentation.depth
            # print(f"{indent}ENTER {name}")
            Instrumentation.depth += 1
            
            start = time.time()
            try:
                return func(*args, **kwargs)
            finally:
                duration = (time.time() - start) * 1000
                from services.logging_service import LoggingService
                LoggingService.log_timing(name, duration)
                Instrumentation.depth -= 1
                # indent = "  " * Instrumentation.depth
                # print(f"{indent}EXIT {name} Duration: {duration:.2f} ms")
                Instrumentation.active_calls.pop()
        return wrapper

    @staticmethod
    def heartbeat():
        now = time.time()
        diff = (now - Instrumentation.last_heartbeat) * 1000
        if diff > 500:
            print(f"\nGUI BLOCKED")
            print(f"Blocked for: {diff:.2f} ms")
            print(f"Last callback: {Instrumentation.last_callback}")
            print(f"Active calls: {Instrumentation.active_calls}")
            # print(f"Current thread: {threading.current_thread().name}")
        Instrumentation.last_heartbeat = now

    @staticmethod
    def instrument_population(table_name, rows, cols, set_row_count_time, set_item_time, sort_time, total_time):
        print(f"\nTABLE POPULATION: {table_name}")
        print(f"Rows: {rows}")
        print(f"Columns: {cols}")
        print(f"Cells: {rows * cols}")
        print(f"setRowCount time: {set_row_count_time:.2f} ms")
        print(f"setItem time: {set_item_time:.2f} ms")
        print(f"sorting enable time: {sort_time:.2f} ms")
        print(f"total populate time: {total_time:.2f} ms\n")

_heartbeat_timer = None

def start_instrumentation():
    global _heartbeat_timer
    _heartbeat_timer = QTimer()
    _heartbeat_timer.setInterval(100)
    _heartbeat_timer.timeout.connect(Instrumentation.heartbeat)
    _heartbeat_timer.start()
    Instrumentation.last_heartbeat = time.time()
    print("Instrumentation Heartbeat Started")
