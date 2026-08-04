import json
import re
from collections import Counter


class AnalyticsService:
    """Derives reusable research metrics from persisted Etsy listings."""

    STOP_WORDS = {
        "a", "an", "and", "for", "from", "in", "of", "on", "the", "to", "with",
        "this", "that", "your", "you", "by", "is", "it", "or", "handmade",
    }

    def __init__(self, listing_repository):
        self.listing_repository = listing_repository

    def summary(self):
        return self.listing_repository.get_market_summary()

    def summarize_listings(self, listings, keyword_limit=10, ingredient_limit=10, shop_limit=10):
        """Calculate prompt-safe research metrics from an already filtered set."""
        listings = list(listings or [])
        prices = [listing.price for listing in listings if listing.price and listing.price > 0]
        ratings = [listing.rating for listing in listings if listing.rating and listing.rating > 0]
        review_counts = [max(0, listing.review_count or 0) for listing in listings]

        ingredient_counts = Counter()
        shop_metrics = {}
        for listing in listings:
            ingredient_counts.update(self._ingredient_names(listing.ingredients))

            shop_name = (listing.shop or "").strip()
            if shop_name:
                metrics = shop_metrics.setdefault(
                    shop_name,
                    {"shop": shop_name, "listing_count": 0, "total_reviews": 0},
                )
                metrics["listing_count"] += 1
                metrics["total_reviews"] += max(0, listing.review_count or 0)

        top_shops = sorted(
            shop_metrics.values(),
            key=lambda item: (item["total_reviews"], item["listing_count"], item["shop"].casefold()),
            reverse=True,
        )[:shop_limit]

        return {
            "listings_analyzed": len(listings),
            "average_price": sum(prices) / len(prices) if prices else None,
            "average_rating": sum(ratings) / len(ratings) if ratings else None,
            "average_reviews": sum(review_counts) / len(review_counts) if review_counts else None,
            "total_reviews": sum(review_counts),
            "top_ingredients": [
                {"name": name, "listing_count": count}
                for name, count in ingredient_counts.most_common(ingredient_limit)
            ],
            "top_keywords": self.top_keywords_for_listings(listings, keyword_limit),
            "top_shops": top_shops,
        }

    def top_keywords_for_listings(self, listings, limit=20):
        """Return keywords from the provided listing scope without rereading SQLite."""
        counter = Counter()
        for listing in listings:
            words = re.findall(
                r"[a-z0-9]+",
                f"{listing.title or ''} {listing.description or ''}".lower(),
            )
            counter.update(word for word in words if len(word) > 2 and word not in self.STOP_WORDS)
        return [
            {"keyword": keyword, "listing_count": count}
            for keyword, count in counter.most_common(limit)
        ]

    @staticmethod
    def _ingredient_names(value):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                value = [value]

        if not isinstance(value, (list, tuple, set)):
            return []

        return [
            ingredient.strip()
            for ingredient in value
            if isinstance(ingredient, str) and ingredient.strip()
        ]

    def top_keywords(self, limit=20):
        counter = Counter()
        for title, description in self.listing_repository.get_listing_texts():
            words = re.findall(r"[a-z0-9]+", f"{title or ''} {description or ''}".lower())
            counter.update(word for word in words if len(word) > 2 and word not in self.STOP_WORDS)
        return counter.most_common(limit)

    def price_distribution(self, bins=8):
        prices = self.listing_repository.get_price_distribution_data()
        if not prices:
            return [], {"median": None, "q1": None, "q3": None}
        def percentile(fraction):
            index = (len(prices) - 1) * fraction
            lower, upper = int(index), min(int(index) + 1, len(prices) - 1)
            return prices[lower] + (prices[upper] - prices[lower]) * (index - lower)
        minimum, maximum = prices[0], prices[-1]
        width = max((maximum - minimum) / bins, 0.01)
        counts = [0] * bins
        for price in prices:
            counts[min(int((price - minimum) / width), bins - 1)] += 1
        labels = [f"${minimum + index * width:.0f}" for index in range(bins)]
        return list(zip(labels, counts)), {"median": percentile(.5), "q1": percentile(.25), "q3": percentile(.75)}

    def shop_averages(self, limit=10):
        return self.listing_repository.get_shop_averages_data(limit)

    def keyword_intelligence(self, phrases):
        result = []
        for phrase in phrases:
            phrase = phrase.strip()
            if not phrase:
                continue
            rows = self.listing_repository.get_keyword_stats(phrase)
            
            prices = [row[0] for row in rows if row[0] and row[0] > 0]
            ratings = [row[1] for row in rows if row[1] and row[1] > 0]
            reviews = [row[2] or 0 for row in rows]
            competition = len(rows)
            
            rating = sum(ratings) / len(ratings) if ratings else 0
            average_price = sum(prices) / len(prices) if prices else 0
            average_reviews = sum(reviews) / competition if competition else 0
            opportunity = (rating * 10 + min(average_reviews / 100, 30) + min(average_price, 30)) / max(competition, 1)
            result.append({"keyword": phrase, "competition": competition, "rating": rating,
                           "reviews": average_reviews, "price": average_price, "opportunity": opportunity})
        return result
