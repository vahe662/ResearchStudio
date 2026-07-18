print("######## NEW PARSER LOADED ########")

from analysis.filter_engine import FilterEngine
from analysis.keyword_analyzer import KeywordAnalyzer

from providers.mock_provider import MockProvider
from providers.scrapedo import ScrapeDoProvider

from parsers.etsy_search import EtsySearchParser

from database.listing_repository import ListingRepository
from database.database import DATABASE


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

        self.filter = FilterEngine()
        self.parser = EtsySearchParser()

        self.repository = ListingRepository(DATABASE)

        self.keyword_analyzer = KeywordAnalyzer()

    # ----------------------------------------------------
    # Search
    # ----------------------------------------------------

    def search(
        self,
        keyword: str,
        pages: int = 1
    ):

        # -----------------------------------------
        # Mock Provider
        # -----------------------------------------

        if isinstance(self.provider, MockProvider):

            listings = self.provider.search(keyword)

            results = []

            for listing in listings:

                if not self.filter.accept(listing.title):
                    continue

                self.repository.save(listing)

                self.keyword_analyzer.add_listing(
                    listing.title,
                    keyword
                )

                results.append(listing)

            return results

        # -----------------------------------------
        # Live Etsy Search
        # -----------------------------------------

        url = f"https://www.etsy.com/search?q={keyword}"

        html = self.provider.get(url)

        listings = self.parser.parse(html)

        results = []

        print()
        print("=" * 60)
        print("Checking cache...")
        print("=" * 60)
        for listing in listings:

            # Ignore unwanted listings
            if not self.filter.accept(listing.title):
                continue

            # -----------------------------------------
            # CACHE HIT
            # -----------------------------------------

            if self.repository.exists(listing.listing_id):

                cached = self.repository.get_by_listing_id(
                    listing.listing_id
                )

                print(f"[CACHE] {listing.listing_id}")

                if cached is not None:
                    results.append(cached)
                    continue

            # -----------------------------------------
            # CACHE MISS
            # -----------------------------------------

            print(f"[NEW] {listing.listing_id}")

            self.repository.save(listing)

            self.keyword_analyzer.add_listing(
                listing.title,
                keyword
            )

            results.append(listing)

        print()
        print("=" * 60)
        print(f"Returning {len(results)} products")
        print("=" * 60)

        return results

    # ----------------------------------------------------
    # Listing Details
    # ----------------------------------------------------

    def get_listing_details(self, listing_url):

        print(">>> get_listing_details() CALLED <<<")

        from scraper.etsy_listing import EtsyListingScraper

        scraper = EtsyListingScraper(self.provider)

        details = scraper.scrape(listing_url)

        return details

    # ----------------------------------------------------
    # Keywords
    # ----------------------------------------------------

    def get_top_keywords(
            self,
            limit: int = 100
    ):

        return self.keyword_analyzer.top_keywords(limit)