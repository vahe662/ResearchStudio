from providers.scrapedo import ScrapeDoProvider
from parsers.etsy_search import EtsySearchParser
from database.listing_repository import ListingRepository


class EtsyService:

    def __init__(self):
        self.provider = ScrapeDoProvider()
        self.parser = EtsySearchParser()
        self.repository = ListingRepository("etsy.db")

    def search(self, keyword):

        url = f"https://www.etsy.com/search?q={keyword}"

        html = self.provider.get(url)

        listings = self.parser.parse(html)

        for listing in listings:
            self.repository.save(listing)

        return listings