from database.listing_repository import ListingRepository
from providers.scrapedo import ScrapeDoProvider
from parsers.etsy_search import EtsySearchParser

provider = ScrapeDoProvider()
parser = EtsySearchParser()
repository = ListingRepository("etsy.db")

html = provider.get("https://www.etsy.com/search?q=handmade+soap")

listings = parser.parse(html)

print(f"Found {len(listings)} listings.\n")

for listing in listings:

    repository.save(listing)

print(f"\nSaved {len(listings)} listings.")

print("\nReading database...\n")

saved_listings = repository.get_all()

for listing in saved_listings:
    print(f"{listing.title} | ${listing.price:.2f} | {listing.shop}")

print("\nDone!")