import math
import logging

logger = logging.getLogger(__name__)

class OpportunityService:
    def __init__(self, repository):
        self.repository = repository

    def get_top_opportunities(self, limit=10):
        rows = self.repository.get_raw_category_metrics(limit)
        
        results = []
        max_raw_score = 0
        raw_results = []
        
        for row in rows:
            competition = row["competition"]
            avg_price = row["avg_price"] or 0
            avg_rating = row["avg_rating"] or 0
            avg_reviews = row["avg_reviews"] or 0
            
            # Score formula: prefers high price, high rating, but penalizes high competition
            raw_score = (avg_price * avg_rating * math.log10(avg_reviews * competition + 10)) / (math.sqrt(competition) + 1)
            if raw_score > max_raw_score: max_raw_score = raw_score
            raw_results.append((row, raw_score))
            
        for row, raw_score in raw_results:
            score = (raw_score / max_raw_score * 100) if max_raw_score > 0 else 0
            results.append({
                "keyword": row["category"],
                "category": row["category"],
                "competition": row["competition"],
                "avg_price": row["avg_price"] or 0,
                "avg_rating": row["avg_rating"] or 0,
                "avg_reviews": row["avg_reviews"] or 0,
                "score": score
            })
        return results

    def get_ingredient_opportunities(self, limit=10):
        # Already mostly SQL aggregated, but we keep it here for consistency
        return self.repository.get_raw_ingredient_opportunities(limit)

    def get_price_opportunities(self):
        return self.repository.get_raw_price_opportunities()

    def get_shop_opportunities(self, limit=10):
        return self.repository.get_raw_shop_opportunities(limit)
