import re
from collections import Counter


class KeywordAnalyzer:

    def __init__(self):
        self.counter = Counter()

    def add_listing(self, title, description):

        text = f"{title} {description}".lower()

        text = re.sub(r"[^a-z0-9 ]", " ", text)

        words = text.split()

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

    def top_keywords(self, limit=100):
        return self.counter.most_common(limit)