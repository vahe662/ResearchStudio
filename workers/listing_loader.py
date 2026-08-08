
import logging
import threading
import time

from PySide6.QtCore import QObject, Signal

from performance_tracker import TRACKER
from ui.debug.debug_manager import DebugManager
from ui.utils import SCRAPER_SIGNALS

logger = logging.getLogger(__name__)


class ListingLoader(QObject):
    progress = Signal(int, dict, dict, object)
    finished = Signal()

    def __init__(self, service, listings, keyword=None, search_stats=None):
        super().__init__()
        self.service = service
        self.listings = listings
        self.keyword = keyword
        self.search_stats = search_stats or {}
        self._is_running = True
        self.generation = None
        
        rendered_count = sum(1 for l in listings if not getattr(l, 'is_shadow', False))
        shadow_count = len(listings) - rendered_count

        self.stats = {
            "discovered": len(listings),
            "rendered": rendered_count,
            "shadow": shadow_count,
            "queued": len(listings),
            "downloaded": 0,
            "parsed": 0,
            "saved": 0,
            "skipped": 0,
            "succeeded": 0,
            "failed": 0,
            "coverage": 0.0,
            "duplicates": self.search_stats.get("duplicates", 0),
            "filtered": self.search_stats.get("filtered", 0)
        }

        # Initialize Debug Tracker
        self.tracker = DebugManager.instance().listings()
        for i, listing in enumerate(self.listings):
            self.tracker.register_listing(listing.listing_id, keyword=self.keyword, worker_name="ListingLoader")
            self.tracker.listing_queued(listing.listing_id, queue_position=i)

    def stop(self):
        self._is_running = False

    def run(self):
        print(">>> ListingLoader.run() ENTERED")
        from ui.debug.debug_manager import DebugManager
        debug = DebugManager.instance()
        debug.threads().register_thread(threading.current_thread().name)
        debug.threads().thread_started(threading.current_thread().name)
        
        # Register signals
        debug.signals().register_signal("ListingLoader.progress")
        debug.signals().register_signal("ListingLoader.finished")
        
        from ui.instrumentation import Instrumentation
        Instrumentation.update_pipeline("Hydration", "Running")
        Instrumentation.update_pipeline("Merge", "Running")
        Instrumentation.update_pipeline("Save", "Running")
        start_time = time.time()
        download_times = []
        parse_times = []
        
        # Batch Database Cache Check
        logger.info("Performing batch cache check for %d listings", len(self.listings))
        lids = [l.listing_id for l in self.listings]
        cached_map = self.service.repository.get_batch_by_ids(lids)
        for listing in self.listings:
            cached = cached_map.get(listing.listing_id)
            if cached and (cached.description or cached.ingredients or cached.materials):
                for key, value in cached.__dict__.items():
                    if value and hasattr(listing, key):
                        setattr(listing, key, value)

        to_save_batch = []
        for index, listing in enumerate(self.listings):
            print(f">>> Processing {index + 1}/{len(self.listings)}")
            if not self._is_running:
                logger.info("ListingLoader STOPPED by user request")
                break
            
            # Record hydration started
            # Record hydration started
            self.tracker.hydration_started([listing.listing_id])
            hydration_finished = False
            
            try:
                loop_start = time.time()
                
                # ---------------------------------------------
                # Already cached in memory or DB?
                # ---------------------------------------------
                if (
                        listing.description
                        or listing.ingredients
                        or listing.materials
                ):

                    logger.info(f"[CACHE] {listing.listing_id}")
                    Instrumentation.record_cache_hit("hydration")
                    self.stats["skipped"] += 1
                    self.stats["succeeded"] += 1
                    downloading = 0
                    
                    details = {
                        "title": listing.title,
                        "price": listing.price,
                        "price_min": listing.price_min,
                        "price_max": listing.price_max,
                        "currency": listing.currency,
                        "shop": listing.shop,
                        "rating": listing.rating,
                        "review_count": listing.review_count,
                        "description": listing.description,
                        "ingredients": listing.ingredients,
                        "materials": listing.materials,
                        "bestseller": listing.bestseller,
                        "etsy_pick": listing.etsy_pick,
                    }

                    self.tracker.hydration_finished([listing.listing_id])
                    hydration_finished = True
                    TRACKER.record_timestamp(listing.listing_id, "Hydrated")

                else:

                    logger.info(f"[DOWNLOAD] {listing.listing_id}")
                    Instrumentation.record_cache_miss("hydration")
                    self.stats["downloaded"] += 1
                    downloading = 1

                    request_start = time.time()

                    logger.info(
                        "START listing %s",
                        listing.listing_id,
                    )

                    details = self.service.get_listing_details(
                        listing,
                        self.keyword,
                        commit=False
                    )

                    logger.info(
                        "END listing %s took %.2f sec",
                        listing.listing_id,
                        time.time() - request_start,
                    )

                    self.tracker.hydration_finished([listing.listing_id])
                    hydration_finished = True
                    TRACKER.record_timestamp(listing.listing_id, "Hydrated")
                    
                    download_finish = time.time()
                    download_times.append(download_finish - loop_start)
                    
                    if details:
                        logger.info(f"[SUCCESS] {listing.listing_id}")
                        self.stats["parsed"] += 1
                        self.stats["saved"] += 1
                        self.stats["succeeded"] += 1
                        parse_times.append(0.05) 
                        to_save_batch.append(listing)
                    else:
                        logger.error(f"[FAILED] {listing.listing_id}")
                        self.stats["failed"] += 1
                        Instrumentation.log_error("Hydration failed", "ListingLoader", listing.listing_id)
                    
                    downloading = 0

                self.stats["queued"] = len(self.listings) - (index + 1)
                
                # Update global hydration stats
                Instrumentation.hydration_stats["server"] = self.stats["discovered"]
                Instrumentation.hydration_stats["hydrated"] = self.stats["succeeded"]
                Instrumentation.hydration_stats["duplicates"] = self.stats["duplicates"]
                
                if self.stats["discovered"] > 0:
                    self.stats["coverage"] = (self.stats["succeeded"] / self.stats["discovered"]) * 100

                # Scraper Monitor stats
                elapsed = time.time() - start_time
                avg_download = sum(download_times) / len(download_times) if download_times else 0
                rpm = (self.stats["downloaded"] / elapsed) * 60 if elapsed > 0 else 0
                
                # Capture worker utilization
                active_workers = threading.active_count()
                
                monitor_stats = self.stats.copy()
                monitor_stats.update({
                    "current_listing_id": listing.listing_id,
                    "current_url": listing.listing_url,
                    "current_title": listing.title,
                    "elapsed_time": elapsed,
                    "avg_download_time": avg_download,
                    "rpm": rpm,
                    "success_rate": (self.stats["succeeded"] / (index + 1)) * 100 if (index + 1) > 0 else 0,
                    "downloading": downloading,
                    "active_workers": active_workers,
                    "queue_length": self.stats["queued"]
                })
                SCRAPER_SIGNALS.stats_updated.emit(monitor_stats)
                Instrumentation.scraper_stats = monitor_stats
                
                # Emit copies to ensure thread safety when crossing to UI thread
                emit_details = details.copy() if details else {}
                emit_details["listing_id"] = listing.listing_id
                
                TRACKER.record_timestamp(listing.listing_id, "progress.emit START")
                start_emit = time.time()
                
                self.progress.emit(index, emit_details, self.stats.copy(), self.generation)
                TRACKER.record_duration(listing.listing_id, "progress.emit", time.time() - start_emit)
                TRACKER.record_timestamp(listing.listing_id, "progress.emit END")
                TRACKER.increment_count("progress_signals")
                
                from ui.debug.debug_manager import DebugManager
                DebugManager.instance().signals().signal_emitted("ListingLoader.progress", {"listing_id": listing.listing_id, "index": index})
                logger.info(
                    "DETAILS CHECK: listing=%s type=%s bool=%s keys=%s",
                    listing.listing_id,
                    type(details).__name__,
                    bool(details),
                    list(details.keys()) if isinstance(details, dict) else details,
                )

                if details:
                    self.tracker.listing_completed(listing.listing_id)
                else:
                    self.tracker.listing_failed(listing.listing_id, error="Details missing")

                # Batch save logic
                if to_save_batch and (
                        len(to_save_batch) >= 20
                        or index == len(self.listings) - 1
                ):
                    try:
                        first_lid = to_save_batch[0].listing_id

                        self.tracker.save_started(first_lid)
                        try:
                            self.service.repository.save_batch(to_save_batch)
                        finally:
                            self.tracker.save_finished(first_lid)

                        to_save_batch.clear()

                    except Exception:
                        logger.exception("Error in ListingLoader batch save")

            except Exception as e:
                logger.error(f"Error in ListingLoader: {e}", exc_info=True)
                Instrumentation.log_error(e, "ListingLoader", listing.listing_id)
                self.stats["failed"] += 1
                
                self.tracker.listing_failed(listing.listing_id, error=str(e))
                self.progress.emit(index, {"listing_id": listing.listing_id}, self.stats.copy(), self.generation)
            finally:
                if not hydration_finished:
                    try:
                        self.tracker.hydration_finished([listing.listing_id])
                    except Exception:
                        pass

        # Final hydration completed
        Instrumentation.update_pipeline("Hydration", "Completed", (time.time() - start_time) * 1000)
        Instrumentation.update_pipeline("Merge", "Completed")
        Instrumentation.update_pipeline("Save", "Completed")
        Instrumentation.update_pipeline("Populate UI", "Completed")

        try:
            SCRAPER_SIGNALS.crawl_finished.emit({
                "elapsed_time": time.time() - start_time,
                "avg_download_time": sum(download_times) / len(download_times) if download_times else 0,
                "avg_parse_time": sum(parse_times) / len(parse_times) if parse_times else 0,
                "stats": self.stats.copy()
            })
        finally:
            from ui.debug.debug_manager import DebugManager
            DebugManager.instance().signals().signal_emitted("ListingLoader.finished")
            DebugManager.instance().threads().thread_finished(threading.current_thread().name)
            self.finished.emit()
