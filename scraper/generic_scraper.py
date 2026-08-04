import logging
import time
from models.supplier import Supplier
from parsers.generic_parser import GenericParser

logger = logging.getLogger(__name__)

class GenericScraper:
    def __init__(self, supplier: Supplier, provider):
        self.supplier = supplier
        self.provider = provider
        self.parser = GenericParser(supplier)

    def search(self, keyword):
        if not self.supplier.enabled:
            logger.info(f"Supplier {self.supplier.name} is disabled.")
            return []

        if not self.supplier.search_url_template:
            logger.error(f"No search URL template for {self.supplier.name}")
            return []

        url = self.supplier.search_url_template.replace("{query}", keyword)
        logger.info(f"Searching {self.supplier.name}: {url}")

        try:
            html = self.provider.get(url)
            if not html:
                logger.error(f"Failed to download search results from {self.supplier.name}")
                return []

            return self.parser.parse_search_results(html)
        except Exception as e:
            logger.exception(f"Error searching {self.supplier.name}: {e}")
            return []

    def scrape_listing(self, url):
        logger.info(f"Scraping product from {self.supplier.name}: {url}")

        try:
            html = self.provider.get(url)
            if not html:
                logger.error(f"Failed to download product page from {self.supplier.name}")
                return None

            return self.parser.parse_product_details(html)
        except Exception as e:
            logger.exception(f"Error scraping product from {self.supplier.name}: {e}")
            return None
