from analysis.filter_engine import FilterEngine
from providers.mock_provider import MockProvider
from providers.scrapedo import ScrapeDoProvider
from parsers.etsy_search import EtsySearchParser
from database.listing_repository import ListingRepository


class EtsyService:
    ############################################################
    # Provider Selection
    #
    # Uncomment ONE provider only.
    ############################################################

    def __init__(self):


        from analysis.filter_engine import FilterEngine
        self.filter = FilterEngine()

        # Live Etsy Provider
        # self.provider = ScrapeDoProvider()

        # Mock Provider (Offline Development)
        self.provider = MockProvider()
        self.filter = FilterEngine()
        self.parser = EtsySearchParser()
        self.repository = ListingRepository("etsy.db")



    def search(self, keyword):

        # ----------------------------
        # Mock Provider
        # ----------------------------
        if isinstance(self.provider, MockProvider):

            listings = self.provider.search(keyword)

            filtered = []

            for listing in listings:

                if self.filter.accept(listing.title):
                    self.repository.save(listing)
                    filtered.append(listing)

            return filtered

        # ----------------------------
        # Scrape.do Provider
        # ----------------------------
        url = f"https://www.etsy.com/search?q={keyword}"

        html = self.provider.get(url)

        listings = self.parser.parse(html)

        filtered_listings = []

        for listing in listings:

            if self.filter.accept(listing.title):
                self.repository.save(listing)
                filtered_listings.append(listing)

        return filtered_listings