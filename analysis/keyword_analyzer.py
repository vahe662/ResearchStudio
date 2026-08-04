import re
import logging
import traceback
from collections import Counter

logger = logging.getLogger(__name__)

class KeywordAnalyzer:

    def __init__(self):
        self.counter = Counter()

    def add_listing(self, title, description):
        logger.debug("Entering KeywordAnalyzer.add_listing")
        try:
            text = f"{title} {description}".lower()

            logger.debug("Before regex sub")
            text = re.sub(r"[^a-z0-9 ]", " ", text)
            logger.debug("After regex sub")

            words = text.split()

            logger.info(f"DEBUG: Counting {len(words)} words and phrases")
            # Count single words
            for word in words:
                self.counter[word] += 1

            # Count 2-word phrases
            for i in range(len(words) - 1):
                phrase = f"{words[i]} {words[i + 1]}"
                self.counter[phrase] += 1

            # Count 3-word phrases
            for i in range(len(words) - 2):
                phrase = f"{words[i]} {words[i + 1]} {words[i + 2]}"
                self.counter[phrase] += 1
            logger.debug("Counting finished")
        except Exception as e:
            logger.error(f"DEBUG: Exception in KeywordAnalyzer.add_listing: {e}")
            logger.error(traceback.format_exc())
            raise

    def top_keywords(self, limit=100):
        return self.counter.most_common(limit)
