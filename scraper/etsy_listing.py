import logging
import os
import time
import traceback

from parsers.etsy_listing import EtsyListingParser

logger = logging.getLogger(__name__)


class EtsyListingScraper:

    def __init__(self, provider):
        logger.debug("Initializing EtsyListingScraper")
        try:
            self.provider = provider
            logger.debug("Before creating EtsyListingParser")
            self.parser = EtsyListingParser()
            logger.debug("After creating EtsyListingParser")
        except Exception as e:
            logger.error(f"DEBUG: Exception in EtsyListingScraper.__init__: {e}")
            logger.error(traceback.format_exc())
            raise

    # =====================================================

    def scrape(self, listing_url, listing_id=None):
        from ui.debug.debug_manager import DebugManager
        tracker = DebugManager.instance().listings()

        logger.info(f"DEBUG: Entering EtsyListingScraper.scrape(url={listing_url})")

        try:
            logger.info(f"Downloading listing: {listing_url}")

            if listing_id:
                tracker.download_started(listing_id)

            start_download = time.perf_counter()

            logger.info(f"DEBUG: Before self.provider.get('{listing_url}')")

            html = self.provider.get(listing_url)

            duration = time.perf_counter() - start_download
            DebugManager.instance().performance().record_duration(
                "Download Time",
                duration,
            )

            logger.info(
                f"DEBUG: After self.provider.get. Size: {len(html) if html else 0} bytes"
            )

            if listing_id:
                tracker.download_finished(listing_id)

            if not html:
                logger.error(f"Failed to download listing: {listing_url}")
                return None

            logger.debug("Before save_debug_html")
            self.save_debug_html(html)
            logger.debug("After save_debug_html")

            if listing_id:
                tracker.parse_started(listing_id)

            try:
                start_parse = time.perf_counter()

                logger.debug("Before self.parser.parse(html)")

                result = self.parser.parse(
                    html,
                    listing_id=listing_id,
                )

                duration = time.perf_counter() - start_parse

                DebugManager.instance().performance().record_duration(
                    "Parse Time",
                    duration,
                )

                logger.info(
                    f"DEBUG: After self.parser.parse. Success: {result is not None}"
                )

            finally:
                if listing_id:
                    tracker.parse_finished(listing_id)

            if not result:
                logger.warning(
                    f"Failed to parse listing details: {listing_url}"
                )

            return result

        except Exception as e:
            logger.error(f"DEBUG: Exception in EtsyListingScraper.scrape: {e}")
            logger.error(traceback.format_exc())
            logger.exception(
                f"Unexpected error scraping {listing_url}: {e}"
            )
            return None

    # =====================================================

    def save_debug_html(self, html):

        os.makedirs("debug", exist_ok=True)

        filename = os.path.join(
            "debug",
            "listing_page.html",
        )

        with open(
            filename,
            "w",
            encoding="utf-8",
        ) as f:

            f.write(html)

        print(f"Saved {filename}")