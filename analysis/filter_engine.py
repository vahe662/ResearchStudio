import logging
import time
import traceback

from performance_tracker import TRACKER

logger = logging.getLogger(__name__)

class FilterEngine:

    def __init__(self, blacklist_repository=None):

        self.blacklist_repository = blacklist_repository

        # Reject these listings
        self.blacklist = [

            "mold",
            "molds",

            "cutter",
            "cutters",

            "stamp",
            "stamps",

            "soap dish",
            "soap dishes",

            "soap dispenser",

            "making kit",

            "supplies",

            "lye",

            "mica",

            "pigment",

            "colorant",

            "fragrance oil",



            "packaging",

            "label",



            "rack",

            "thermometer",

            "pitcher",

            "wax melter",
        ]

    def accept(self, title, shop="", category="", listing_id=""):
        TRACKER.record_timestamp(listing_id, "FilterEngine.accept START")
        TRACKER.increment_count("blacklist_lookups")
        start_time = time.time()
        logger.info(f"DEBUG: Entering FilterEngine.accept(ID: {listing_id})")
        try:
            title = title or ""
            shop = shop or ""
            category = category or ""
            listing_id = str(listing_id or "")

            title = title.lower()

            logger.debug("Checking local blacklist")
            for word in self.blacklist:

                if word in title:
                    logger.info(f"DEBUG: Rejected by local blacklist word: {word}")
                    return False

            if self.blacklist_repository:
                logger.debug("Checking blacklist repository")
                try:
                    rules = self.blacklist_repository.rules_by_type()
                    normalized_title = title.lower()
                    if listing_id.lower() in rules["listing"]:
                        logger.debug("Rejected by repository listing rule")
                        return False
                    if shop.lower() in rules["shop"]:
                        logger.debug("Rejected by repository shop rule")
                        return False
                    if category.lower() in rules["category"]:
                        logger.debug("Rejected by repository category rule")
                        return False
                    if any(keyword in normalized_title for keyword in rules["keyword"]):
                        logger.debug("Rejected by repository keyword rule")
                        return False
                except Exception as e:
                    logger.error(f"DEBUG: Exception in blacklist_repository rules check: {e}")
                    logger.error(traceback.format_exc())
                    raise

            logger.debug("Filter accepted")
            TRACKER.record_duration(listing_id, "FilterEngine.accept", time.time() - start_time)
            TRACKER.record_timestamp(listing_id, "FilterEngine.accept END")
            return True
        except Exception as e:
            logger.error(f"DEBUG: Exception in FilterEngine.accept: {e}")
            logger.error(traceback.format_exc())
            raise
