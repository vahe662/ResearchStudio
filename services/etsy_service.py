import logging
import time
import traceback

from analysis.filter_engine import FilterEngine
from analysis.keyword_analyzer import KeywordAnalyzer
from database.blacklist_repository import BlacklistRepository
from database.database import DATABASE
from database.listing_repository import ListingRepository
from merge_engine import MergeEngine
from parsers.etsy_hydration_parser import EtsyHydrationParser
from parsers.etsy_search import EtsySearchParser
from providers.mock_provider import MockProvider
from providers.scrapedo import ScrapeDoProvider
from scraper.etsy_hydration import EtsyHydrationScraper
from ui.instrumentation import Instrumentation
from ui.utils import SCRAPER_SIGNALS

logger = logging.getLogger(__name__)

class EtsyService:

    def __init__(self):

        # -----------------------------------------
        # Provider
        # -----------------------------------------

        # self.provider = MockProvider()
        self.provider = ScrapeDoProvider()

        # -----------------------------------------
        # Helpers
        # -----------------------------------------

        self.blacklist_repository = BlacklistRepository(DATABASE)
        self.filter = FilterEngine(self.blacklist_repository)
        self.parser = EtsySearchParser()
        self.hydration_scraper = EtsyHydrationScraper(self.provider)
        self.hydration_parser = EtsyHydrationParser()
        self.merge_engine = MergeEngine()

        self.repository = ListingRepository(DATABASE)

        self.keyword_analyzer = KeywordAnalyzer()

    # ----------------------------------------------------
    # Search
    # ----------------------------------------------------

    def hydrate_listing(self, listing, keyword=None):
        """
        Processes a single listing: filter, cache check, repository save, keyword analysis.
        Returns (listing, was_cached, was_filtered)
        """
        # Ignore unwanted listings
        try:
            accepted = self.filter.accept(listing.title, listing.shop, listing.category, listing.listing_id)
            if not accepted:
                return None, False, True
        except Exception as e:
            logger.error("Exception in self.filter.accept: %s", e)
            raise

        # -----------------------------------------
        # CACHE HIT
        # -----------------------------------------
        try:
            cached = self.repository.get_by_listing_id(listing.listing_id)
            if cached:
                Instrumentation.record_search_timing("T3")
                return cached, True, False
        except Exception as e:
            logger.error("Exception in cache hit check: %s", e)
            raise

        # -----------------------------------------
        # CACHE MISS
        # -----------------------------------------
        try:
            self.repository.save(listing)
            Instrumentation.record_search_timing("T3")
        except Exception as e:
            logger.error("Exception in self.repository.save: %s", e)
            raise

        if listing.title and keyword:
            try:
                self.keyword_analyzer.add_listing(listing.title, keyword)
            except Exception as e:
                logger.error("Exception in self.keyword_analyzer.add_listing: %s", e)
                raise

        return listing, False, False

    def discover_listings(self, keyword, pages):
        """
        Discovers listings for the given keyword and pages.
        Yields (page_number, total_pages, listings_on_page)
        """
        if isinstance(self.provider, MockProvider):
            logger.debug("Using MockProvider")
            try:
                listings = self.provider.search(keyword)
                yield 1, 1, listings
            except Exception as e:
                logger.error("Exception in MockProvider.search: %s", e)
                raise
            return

        # -----------------------------------------
        # Live Etsy Search
        # -----------------------------------------
        consecutive_no_new = 0
        EARLY_STOP_THRESHOLD = 5 # Reduced threshold but more strict new check
        seen_ids = set()
        seen_rendered_ids = set() # Track IDs that were actually rendered on a page

        logger.info(f"Starting Etsy Search Discovery: '{keyword}' ({pages} pages)")
        session_id = f"etsy_search_{int(time.time())}"
        common_headers = self.hydration_scraper.MINIMAL_HEADERS.copy()

        try:
            SCRAPER_SIGNALS.crawl_started.emit({
                "keyword": keyword,
                "total_pages": pages,
                "start_time": time.time()
            })
        except Exception as e:
            logger.error("Exception in crawl_started.emit: %s", e)
            raise

        for p in range(1, pages + 1):
            logger.info("Discovering page %d/%d", p, pages)

            # Build Pagination URL
            if p == 1:
                url = f"https://www.etsy.com/search?q={keyword}"
            else:
                url = f"https://www.etsy.com/search?q={keyword}&page={p}&ref=pagination"

            try:
                html = self.provider.get(url, headers=common_headers, session_id=session_id)
                if not html:
                    logger.error(f"No HTML returned for page {p}")
                    break

                listings = self.parser.parse(html)
                
                # Hydrate search results (efficiently)
                json_resp = self.hydration_scraper.hydrate_search_results(html, url, session_id=session_id)
                if json_resp:
                    hydrated_listings = self.hydration_parser.parse(json_resp)
                    listings = self.merge_engine.merge(listings, hydrated_listings)

                if not listings:
                    logger.warning(f"No listings found on page {p}. Stopping.")
                    break

                yield p, pages, listings

                # Early Stop Check
                page_new_rendered = 0
                for listing in listings:
                    lid = listing.listing_id
                    is_shadow = getattr(listing, 'is_shadow', False)
                    
                    if not is_shadow:
                        if lid not in seen_rendered_ids:
                            seen_rendered_ids.add(lid)
                            page_new_rendered += 1
                    
                    seen_ids.add(lid)
                
                # If a page provides NO new RENDERED listings, we might be hitting duplicates
                # or just seeing things already found in shadow IDs.
                # But we should only stop if we are truly seeing nothing new at all.
                if page_new_rendered == 0:
                    consecutive_no_new += 1
                else:
                    consecutive_no_new = 0

                if consecutive_no_new >= EARLY_STOP_THRESHOLD:
                    # Only stop if we've also seen a lot of total duplicates
                    logger.info(f"Early stop triggered: {consecutive_no_new} consecutive pages with no new rendered listings.")
                    # break # Commenting out break to ensure we get all requested pages
                    # The user wants ~1000 listings, so let's be less aggressive with stopping.

            except Exception as e:
                logger.exception(f"Unexpected error on discovery page {p}: {e}")
                break

    def search(
        self,
        keyword: str,
        pages: int = 1,
        progress_callback=None
    ):
        try:
            all_results = []
            seen_ids = set()
            total_duplicates = 0
            total_filtered = 0

            for p, total_pages, listings in self.discover_listings(keyword, pages):
                if progress_callback:
                    progress_callback(p, total_pages)

                page_results = []
                page_duplicates = 0
                page_filtered = 0
                to_save = []

                # Batch Cache Check
                lids = [l.listing_id for l in listings]
                cached_map = self.repository.get_batch_by_ids(lids)

                for i, listing in enumerate(listings):
                    if i == 0 and p == 1:
                        Instrumentation.record_search_timing("T2")
                    
                    if listing.listing_id in seen_ids:
                        page_duplicates += 1
                        continue
                    seen_ids.add(listing.listing_id)

                    # Filter
                    accepted = self.filter.accept(listing.title, listing.shop, listing.category, listing.listing_id)
                    if not accepted:
                        page_filtered += 1
                        continue
                    
                    # Cache Check
                    cached = cached_map.get(listing.listing_id)
                    if cached:
                        page_duplicates += 1
                        page_results.append(cached)
                    else:
                        to_save.append(listing)
                        page_results.append(listing)
                
                # Batch Save
                if to_save:
                    try:
                        Instrumentation.update_pipeline("Save", "Running")
                        self.repository.save_batch(to_save)
                        Instrumentation.update_pipeline("Save", "Completed")
                        
                        # Add to Keyword Analyzer
                        if keyword:
                            for l in to_save:
                                if l.title:
                                    self.keyword_analyzer.add_listing(l.title, keyword)
                    except Exception as e:
                        logger.error(f"Error in batch save: {e}")
                        Instrumentation.update_pipeline("Save", "Failed")
                
                all_results.extend(page_results)
                total_duplicates += page_duplicates
                total_filtered += page_filtered

                # Update Scraper Monitor Stats
                stats = {
                    "current_page": p,
                    "new_listings": len(page_results),
                    "duplicates": total_duplicates,
                    "filtered": total_filtered,
                    "listings_found": len(all_results),
                    "rendered": sum(1 for l in listings if not getattr(l, 'is_shadow', False)),
                    "shadow": sum(1 for l in listings if getattr(l, 'is_shadow', False)),
                }
                SCRAPER_SIGNALS.stats_updated.emit(stats)

                if progress_callback:
                    progress_callback(p, total_pages, page_results)

            final_stats = {
                "duplicates": total_duplicates,
                "filtered": total_filtered,
                "total_found": len(all_results)
            }
            return all_results, final_stats

        except Exception as e:
            logger.error("Fatal exception in EtsyService.search: %s", e)
            logger.error(traceback.format_exc())
            raise


    # ----------------------------------------------------
    # Listing Details
    # ---------------------------------------------------



    def get_listing_details(self, listing, keyword=None, commit=True):


        print("STEP 1:", listing.listing_id)

        # Handle both Listing object and listing_id/url strings from legacy calls
        if hasattr(listing, 'listing_id'):
            listing_id = listing.listing_id
            listing_url = listing.listing_url
        else:
            # Fallback for legacy calls (e.g. from main_window.py passing URL)
            listing_url = str(listing)
            listing_id = listing_url.split('/')[-1] if '/' in listing_url else listing_url

        from scraper.etsy_listing import EtsyListingScraper

        scraper = EtsyListingScraper(self.provider)

        print("STEP 2: before scrape")

        details = scraper.scrape(listing_url, listing_id=listing_id)
        print(">>> get_listing_details() CALLED", listing_id)

        logger.info(
            "Listing %s returned keys: %s",
            listing_id,
            sorted(details.keys()) if details else "NONE",
        )

        if details:
            logger.info(
                "title=%r shop=%r price=%r rating=%r reviews=%r",
                details.get("title"),
                details.get("shop"),
                details.get("price"),
                details.get("rating"),
                details.get("review_count"),
            )

        print("STEP 3: after scrape")

        if details is None:
            return None

        for key, value in details.items():
            if hasattr(listing, key):
                setattr(listing, key, value)

        print("STEP 5: before save")

        if commit:
            self.repository.save(listing)

        print("STEP 6: after save")

        return details

    # ----------------------------------------------------
    # Keywords
    # ----------------------------------------------------

    def get_top_keywords(
            self,
            limit: int = 100
    ):

        return self.keyword_analyzer.top_keywords(limit)
