import logging
import os
import sys

# Ensure project root is in path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

from database.listing_repository import ListingRepository
from scraper.etsy_hydration import EtsyHydrationScraper
from parsers.etsy_hydration_parser import EtsyHydrationParser
from providers.scrapedo import ScrapeDoProvider

# Import DATABASE constant if available, else use default
try:
    from database.database import DATABASE
except ImportError:
    DATABASE = os.path.join(BASE_DIR, "data", "etsy.db")

logger = logging.getLogger(__name__)

class ListingRepairTool:
    def __init__(self, repository: ListingRepository, provider: ScrapeDoProvider):
        self.repository = repository
        self.scraper = EtsyHydrationScraper(provider)
        self.parser = EtsyHydrationParser()
        self.provider = provider

    def repair_incomplete(self, batch_size=38):
        """
        Finds listings in the DB with missing critical info and updates them.
        """
        incomplete_ids = self._get_incomplete_ids()
        if not incomplete_ids:
            logger.info("No incomplete listings found in database.")
            return 0
        
        logger.info(f"Found {len(incomplete_ids)} incomplete listings. Starting repair...")
        
        # 1. Get a CSRF token from a fresh search page
        dummy_url = "https://www.etsy.com/search?q=soap"
        logger.info(f"Fetching fresh Etsy page for CSRF token: {dummy_url}")
        html = self.provider.get(dummy_url)
        if not html:
            logger.error("Failed to get fresh Etsy page for CSRF token")
            return 0

        total_repaired = 0
        for i in range(0, len(incomplete_ids), batch_size):
            batch = incomplete_ids[i:i + batch_size]
            logger.info(f"Repairing batch {i//batch_size + 1} ({len(batch)} IDs)...")
            
            # 2. Fetch hydrated data
            json_resp = self.scraper.hydrate_ids(batch, html, dummy_url)
            if not json_resp:
                logger.warning(f"Failed to hydrate batch starting with {batch[0]}")
                continue
                
            # 3. Parse and Save
            listings = self.parser.parse(json_resp)
            if not listings:
                logger.warning(f"No listings parsed from hydration response for batch starting with {batch[0]}")
                continue

            for listing in listings:
                self.repository.save(listing)
                total_repaired += 1
                
        logger.info(f"Repair complete. Updated {total_repaired} listings.")
        return total_repaired

    def _get_incomplete_ids(self):
        """
        Query DB for listings missing title, price, or shop.
        """
        cursor = self.repository.connection.cursor()
        # We consider a listing incomplete if it lacks title, price, shop, or rating info.
        # Note: some legitimate listings might have 0 price or rating, but in search context
        # these are usually signs of missing hydration data.
        query = """
            SELECT listing_id FROM listings 
            WHERE title IS NULL OR title = '' 
               OR price = 0 
               OR shop IS NULL OR shop = ''
               OR rating = 0
               OR review_count = 0
        """
        cursor.execute(query)
        return [row[0] for row in cursor.fetchall()]

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    repo = ListingRepository(DATABASE)
    provider = ScrapeDoProvider()
    tool = ListingRepairTool(repo, provider)
    tool.repair_incomplete()
