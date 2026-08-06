import json
import logging
import os
import sys

# Ensure project root is in path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

from merge_engine import MergeEngine
from parsers.etsy_hydration_parser import EtsyHydrationParser
from parsers.etsy_search import EtsySearchParser
from providers.scrapedo import ScrapeDoProvider
from scraper.etsy_hydration import EtsyHydrationScraper

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_pipeline():
    keyword = "handcrafted soap"
    url = f"https://www.etsy.com/search?q={keyword}"
    
    provider = ScrapeDoProvider()
    search_parser = EtsySearchParser()
    hydration_scraper = EtsyHydrationScraper(provider)
    hydration_parser = EtsyHydrationParser()
    merge_engine = MergeEngine()
    
    # 1. Search
    logger.info(f"Step 1: Searching for '{keyword}'")
    session_id = "test_session_123"
    # Use consistent headers for the initial request
    headers = hydration_scraper.COMMON_HEADERS
    html = provider.get(url, headers=headers, session_id=session_id)
    if not html:
        logger.error("Failed to fetch search page")
        return
        
    base_listings = search_parser.parse(html)
    logger.info(f"Discovered {len(base_listings)} listings (some shadow)")
    
    # 2. Hydrate
    logger.info("Step 2: Hydrating shadow listings")
    json_resp = hydration_scraper.hydrate_search_results(html, url, session_id=session_id)
    if not json_resp:
        logger.error("Hydration request failed (check CSRF token extraction or API response)")
        return
    
    with open("debug/test_hydration_resp.json", "w", encoding="utf-8") as f:
        json.dump(json_resp, f, indent=2)
    logger.info("Saved hydration response to debug/test_hydration_resp.json")
    
    # 3. Parse Hydrated
    logger.info("Step 3: Parsing hydrated data")
    hydrated_listings = hydration_parser.parse(json_resp)
    logger.info(f"Extracted {len(hydrated_listings)} hydrated listings from API response")
    
    # 4. Merge
    logger.info("Step 4: Merging results")
    final_listings = merge_engine.merge(base_listings, hydrated_listings)
    logger.info(f"Final merged count: {len(final_listings)}")
    
    # Verification
    complete_count = sum(1 for l in final_listings if l.title and l.price > 0)
    logger.info(f"Complete listings (with title and price): {complete_count} / {len(final_listings)}")
    
    for l in final_listings[:5]:
        logger.info(f"Sample: ID={l.listing_id}, Price={l.price}, Shop={l.shop}, Title={l.title[:40]}...")

    if complete_count > 10:
        logger.info("SUCCESS: Hydration pipeline verified!")
    else:
        logger.warning("Hydration pipeline produced fewer complete listings than expected. This might be due to scraper detection or changes in Etsy's DOM.")

if __name__ == "__main__":
    test_pipeline()
