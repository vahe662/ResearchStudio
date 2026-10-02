from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.database import DATABASE
from database.listing_repository import ListingRepository
from services.ai.product_classifier import classify_title


class CandidateQualityScorer:
    """
    Scores discovery candidates before expensive AI analysis.

    The scorer uses the candidate frequency plus real listing titles
    associated with the candidate. It does not maintain a manual blacklist
    of marketing phrases.
    """

    MIN_EXAMPLES_FOR_COHERENCE = 3
    MAX_LISTINGS_TO_CHECK = 30

    def __init__(self, database_path: str = DATABASE):
        self.repository = ListingRepository(database_path)

    def close(self) -> None:
        self.repository.close()

    def score(self, candidate: dict[str, Any]) -> dict[str, Any]:
        term = str(candidate.get("term") or "").strip()
        seen = int(candidate.get("times_seen") or 0)

        examples = self._parse_examples(candidate.get("example_listing"))

        real_titles = self._find_real_titles(term)

        titles = self._merge_examples(examples, real_titles)

        frequency_score = self._frequency_score(seen)
        structure_score = self._structure_score(term)

        (
            coherence_score,
            dominant_category,
            category_distribution,
            classified_titles,
        ) = self._coherence_score(titles)

        total = (
            frequency_score * 0.30
            + structure_score * 0.20
            + coherence_score * 0.50
        )

        return {
            "term": term,
            "score": round(total, 4),
            "frequency_score": round(frequency_score, 4),
            "structure_score": round(structure_score, 4),
            "coherence_score": round(coherence_score, 4),
            "dominant_category": dominant_category,
            "category_distribution": category_distribution,
            "examples_checked": len(examples),
            "real_titles_checked": len(real_titles),
            "classified_titles": classified_titles,
        }

    def _find_real_titles(self, term: str) -> list[str]:
        """
        Retrieve representative listing titles containing the candidate.

        SQLite LIKE is used here only to locate examples. The candidate
        itself is normalized before searching.
        """
        normalized = self._normalize(term)

        if not normalized:
            return []

        rows = self.repository.connection.execute(
            """
            SELECT title
            FROM listings
            WHERE title IS NOT NULL
              AND title != ''
              AND LOWER(title) LIKE ?
            LIMIT ?
            """,
            (f"%{normalized}%", self.MAX_LISTINGS_TO_CHECK),
        ).fetchall()

        return [
            str(row["title"]).strip()
            for row in rows
            if str(row["title"] or "").strip()
        ]

    def _merge_examples(
        self,
        stored_examples: list[str],
        real_titles: list[str],
    ) -> list[str]:
        result: list[str] = []
        seen: set[str] = set()

        for title in stored_examples + real_titles:
            normalized = self._normalize(title)

            if not normalized or normalized in seen:
                continue

            seen.add(normalized)
            result.append(title)

        return result

    def _frequency_score(self, seen: int) -> float:
        if seen <= 0:
            return 0.0
        if seen >= 100:
            return 1.0
        if seen >= 50:
            return 0.90
        if seen >= 30:
            return 0.80
        if seen >= 20:
            return 0.70
        if seen >= 10:
            return 0.55
        if seen >= 5:
            return 0.40

        return 0.25

    def _structure_score(self, term: str) -> float:
        words = term.lower().split()

        if not words:
            return 0.0

        score = 1.0

        if len(words) == 1:
            score -= 0.15

        if len(words) > 5:
            score -= 0.20

        if any(len(word) < 3 for word in words):
            score -= 0.15

        if re.search(r"\d", term):
            score -= 0.10

        return max(0.0, min(1.0, score))

    def _coherence_score(
        self,
        titles: list[str],
    ) -> tuple[float, str | None, dict[str, int], int]:
        if not titles:
            return 0.0, None, {}, 0

        categories: list[str] = []

        for title in titles:
            try:
                result = classify_title(title)
                category = str(result.product_type or "OTHER")

                if category == "REVIEW":
                    continue

                categories.append(category)

            except Exception:
                continue

        if not categories:
            return 0.0, None, {}, 0

        counts = Counter(categories)
        dominant_category, dominant_count = counts.most_common(1)[0]

        coherence = dominant_count / len(categories)

        if len(categories) < self.MIN_EXAMPLES_FOR_COHERENCE:
            coherence *= 0.75

        return (
            coherence,
            dominant_category,
            dict(counts),
            len(categories),
        )

    def _parse_examples(self, value: Any) -> list[str]:
        if isinstance(value, list):
            return [str(item) for item in value if str(item).strip()]

        if not value:
            return []

        text = str(value).strip()

        if not text:
            return []

        try:
            parsed = json.loads(text)

            if isinstance(parsed, list):
                return [
                    str(item)
                    for item in parsed
                    if str(item).strip()
                ]

            if isinstance(parsed, dict):
                examples = parsed.get("examples")

                if isinstance(examples, list):
                    return [
                        str(item)
                        for item in examples
                        if str(item).strip()
                    ]

        except Exception:
            pass

        return [text]

    def _normalize(self, text: str) -> str:
        text = text.lower()
        text = re.sub(r"[^a-z0-9\s]+", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()


if __name__ == "__main__":
    scorer = CandidateQualityScorer()

    candidates = [
        {"term": "whipped tallow", "times_seen": 66},
        {"term": "for her", "times_seen": 366},
        {"term": "bath bomb", "times_seen": 53},
        {"term": "makeup bag", "times_seen": 530},
        {"term": "soap dispenser", "times_seen": 69},
        {"term": "gift for her", "times_seen": 301},
    ]

    try:
        for candidate in candidates:
            result = scorer.score(candidate)

            print()
            print("=" * 80)
            print(f"TERM: {result['term']}")
            print(f"SCORE: {result['score']}")
            print(f"FREQUENCY: {result['frequency_score']}")
            print(f"STRUCTURE: {result['structure_score']}")
            print(f"COHERENCE: {result['coherence_score']}")
            print(f"DOMINANT: {result['dominant_category']}")
            print(f"DISTRIBUTION: {result['category_distribution']}")
            print(f"REAL TITLES CHECKED: {result['real_titles_checked']}")
            print(f"CLASSIFIED TITLES: {result['classified_titles']}")

    finally:
        scorer.close()
