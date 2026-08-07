from PySide6.QtCore import QObject, QThread, Signal

from ui.workers.worker_manager import WorkerManager
from workers.listing_loader import ListingLoader


class SearchController(QObject):
    listingFound = Signal(object)

    def __init__(self, window):
        super().__init__()
        self.window = window
        self.worker_manager = WorkerManager.instance()

    def on_listing_found(self, listing):
        self.listingFound.emit(listing)

    def perform_search(self, keyword, pages, progress_callback=None):
        """Blocking part of search, intended to be run in a worker."""

        from ui.debug.debug_manager import DebugManager
        DebugManager.instance().clear()

        from ui.instrumentation import Instrumentation
        Instrumentation.record_search_timing("T1")
        import time
        start = time.time()
        Instrumentation.log_event(f"Search Started: {keyword}", "Search")
        Instrumentation.update_pipeline("Keyword", "Completed")
        Instrumentation.update_pipeline("GET Search Page", "Running")

        def safe_progress(current, total, products=None):
            if progress_callback:
                from PySide6.QtCore import QTimer
                # Ensure UI update happens on the main thread
                QTimer.singleShot(0, self.window, lambda: progress_callback(current, total, products))
            
            if products:
                for product in products:
                    self.on_listing_found(product)
        
        try:
            Instrumentation.update_pipeline("Extract IDs", "Running")
            products, search_stats = self.window.service.search(
                keyword,
                pages,
                progress_callback=safe_progress
            )
            Instrumentation.update_pipeline("GET Search Page", "Completed", (time.time() - start) * 1000)
            Instrumentation.update_pipeline("Extract IDs", "Completed")
            return True, (products, search_stats, keyword)
        except Exception as e:
            Instrumentation.update_pipeline("GET Search Page", "Failed")
            Instrumentation.log_error(e, "SearchController", "Network or Parser Error")
            return False, str(e)

    def start_loader(self, products, search_stats, keyword, generation=None):
        """Starts the background listing loader."""
        import logging
        logger = logging.getLogger(__name__)
        print(f"SearchController.start_loader - {len(products)} products")
        logger.info(f"SearchController.start_loader START - {len(products)} products")
        try:
            # Clean up old loader if exists
            # Clean up old loader if exists
            if hasattr(self.window, "loader_thread") and self.window.loader_thread:
                if self.window.loader_thread.isRunning():
                    logger.info("Cleaning up existing loader thread")

                    if hasattr(self.window, "loader") and self.window.loader:
                        self.window.loader.stop()

                    self.window.loader_thread.quit()


                    # Use a short timeout to avoid blocking UI forever if thread hangs
                    if not self.window.loader_thread.wait(2000):
                        logger.warning("Existing loader thread did not stop in time, abandoning")

            self.window.products = products
            self.window._product_map = {str(p.listing_id): p for p in products}
            logger.info("About to call table.load_products")
            row_items = self.window.table.load_products(products)
            if row_items:
                self.window._item_map = {str(p.listing_id): item for p, item in zip(products, row_items)}
            logger.info("table.load_products returned")

            self.window.loader = None
            self.window.loader_thread = None

            self.window.loader_thread = QThread()
            self.window.loader_thread.setObjectName(f"LoaderThread_{keyword}")

            # Create the loader
            self.window.loader = ListingLoader(
                self.window.service,
                products,
                keyword,
                search_stats
            )

            # Save generation number
            self.window.loader.generation = generation

            # Move loader into worker thread
            self.window.loader.moveToThread(
                self.window.loader_thread
            )

            # Start loader when thread starts
            self.window.loader_thread.started.connect(
                self.window.loader.run
            )

            # Send updates back to the UI
            self.window.loader.progress.connect(
                self.window.update_listing
            )

            # Cleanup
            self.window.loader.finished.connect(
                self.window.loader_thread.quit
            )

            self.window.loader_thread.finished.connect(
                lambda: setattr(self.window, "loader_thread", None)
            )

            self.window.loader.finished.connect(
                self.window.refresh_saved_data
            )

            self.window.loader.finished.connect(
                self.window.loader.deleteLater
            )

            self.window.loader_thread.finished.connect(
                self.window.loader_thread.deleteLater
            )

            # Start

            self.window.loader_thread.start()
            print(">>> Starting loader thread")
            return True

        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Failed to start loader: {e}")
            return False
