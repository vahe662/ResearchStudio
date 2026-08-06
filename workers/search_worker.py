import logging
import threading

from PySide6.QtCore import QObject, QRunnable, Signal

from ui.debug.debug_manager import DebugManager


class SearchWorkerSignals(QObject):
    listingFound = Signal(object)


class SearchWorker(QRunnable):
    def __init__(self, service, keyword, pages):
        super().__init__()
        self.service = service
        self.keyword = keyword
        self.pages = pages
        self.signals = SearchWorkerSignals()

    def run(self):
        """
        Executes the search using discovery and hydration methods.
        Emits listingFound for each valid listing as it is processed.
        """
        debug = DebugManager.instance()
        debug.threads().register_thread(threading.current_thread().name)
        debug.threads().thread_started(threading.current_thread().name)
        debug.signals().register_signal("SearchWorker.listingFound")
        try:
            seen_ids = set()
            for p, total_p, listings in self.service.discover_listings(self.keyword, self.pages):
                for listing in listings:
                    if listing.listing_id in seen_ids:
                        continue
                    seen_ids.add(listing.listing_id)
                    
                    hydrated, is_cached, is_filtered = self.service.hydrate_listing(listing, self.keyword)
                    
                    if hydrated and not is_filtered:
                        self.signals.listingFound.emit(hydrated)
                        DebugManager.instance().signals().signal_emitted("SearchWorker.listingFound", {"listing_id": hydrated.listing_id})
        except Exception as e:
            logging.getLogger(__name__).error(f"SearchWorker failed: {e}")
        finally:
            DebugManager.instance().threads().thread_finished(threading.current_thread().name)
