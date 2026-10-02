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
from services.ai.product_form_evidence import build_product_form_evidence


class CandidateEvidenceAnalyzer:
    """
    Analyzes discovery candidates without deciding whether they should
    be learned.

    The purpose is to expose evidence that can later be used by a
    learning gate.
    """

    MAX_LISTINGS_TO_CHECK = 30

    def __init__(self, database_path: str = DATABASE):
        self.repository = ListingRepository(database_path)

    def close(self) -> None:
        self.repository.close()

    def analyze(self, candidate: dict[str, Any]) -> dict[str, Any]:
        term = str(candidate.get("term") or "").strip()
        seen = int(candidate.get("times_seen") or 0)



        titles = self._find_real_titles(term)

        classifications = []

        for title in titles:
            try:
                result = classify_title(title)

                ai_category = str(
                    result.product_type or "OTHER"
                ).strip()

                ai_confidence = float(
                    result.confidence or 0.0
                )

                category = ai_category
                confidence = ai_confidence

                # If the AI classifier cannot identify the product,
                # use deterministic title evidence.
                if (
                    ai_category.upper() == "OTHER"
                    or ai_confidence <= 0.0
                ):
                    fallback_category = self._fallback_product_category(
                        title
                    )

                    if fallback_category:
                        category = fallback_category
                        confidence = 1.0

                classifications.append(
                    {
                        "title": title,
                        "category": category,
                        "confidence": confidence,
                    }
                )

            except Exception as exc:
                fallback_category = self._fallback_product_category(
                    title
                )

                classifications.append(
                    {
                        "title": title,
                        "category": (
                            fallback_category
                            if fallback_category
                            else "CLASSIFICATION_ERROR"
                        ),
                        "confidence": (
                            1.0
                            if fallback_category
                            else 0.0
                        ),
                        "error": str(exc) if not fallback_category else None,
                    }
                )

            except Exception as exc:
                classifications.append(
                    {
                        "title": title,
                        "category": "CLASSIFICATION_ERROR",
                        "confidence": 0.0,
                        "error": str(exc),
                    }
                )

        category_counts = Counter(
            item["category"]
            for item in classifications
            if item["category"] != "CLASSIFICATION_ERROR"
        )

        classified_count = sum(category_counts.values())

        if classified_count:
            dominant_category, dominant_count = category_counts.most_common(1)[0]
            product_coherence = dominant_count / classified_count
            unknown_ratio = (
                category_counts.get("OTHER", 0) / classified_count
            )
        else:
            dominant_category = None
            product_coherence = 0.0
            unknown_ratio = 0.0

        category_spread = len(category_counts)

        if classified_count:
            entropy = self._normalized_entropy(category_counts)
        else:
            entropy = 0.0

        # Build reusable product-form evidence from the classifications
        # already produced above. This is observational evidence only.
        product_form_input = [
            {
                "title": item["title"],
                "classification": item["category"],
                "confidence": item["confidence"],
            }
            for item in classifications
            if item["category"] != "CLASSIFICATION_ERROR"
        ]

        product_form_evidence = build_product_form_evidence(
            product_form_input
        )

        return {
            "term": term,
            "times_seen": seen,
            "titles_checked": len(titles),
            "classified_count": classified_count,
            "product_coherence": round(product_coherence, 4),
            "unknown_ratio": round(unknown_ratio, 4),
            "category_spread": category_spread,
            "category_entropy": round(entropy, 4),
            "dominant_category": dominant_category,
            "category_distribution": dict(category_counts),
            "product_form_evidence": product_form_evidence,
            "titles": classifications,
        }
    def _fallback_product_category(self, title: str) -> str | None:
        """
        Deterministically classify a title when the AI classifier
        returns OTHER or zero confidence.

        This is evidence extraction only. It does not decide
        whether a candidate should be learned.
        """

        text = self._normalize(title)

        category_patterns = {
            "SOAP_DISPENSERS": [
                "soap dispenser",
                "soap dispensers",
            ],

            "BATH_BOMBS": [
                "bath bomb",
                "bath bombs",
            ],

            "SOAP": [
                "soap bar",
                "soap bars",
                "bar soap",
                "handmade soap",
                "handmade soaps",
                "natural soap",
                "natural soaps",
                "cold process soap",
                "cold process soaps",
            ],

            "SHAMPOO": [
                "shampoo bar",
                "shampoo bars",
                "solid shampoo",
                "shampoo",
            ],

            "CONDITIONER": [
                "conditioner bar",
                "conditioner bars",
                "solid conditioner",
                "conditioner",
            ],

            "BODY_BUTTER": [
                "body butter",
                "body butters",
                "whipped body butter",
                "whipped body butters",
            ],

            "LOTION": [
                "body lotion",
                "body lotions",
                "hand lotion",
                "hand lotions",
                "face lotion",
                "face lotions",
                "lotion",
                "lotions",
            ],

            "BODY_SCRUB": [
                "body scrub",
                "body scrubs",
            ],

            "SUGAR_SCRUB": [
                "sugar scrub",
                "sugar scrubs",
                "body sugar scrub",
            ],

            "DEODORANT": [
                "deodorant",
                "deodorants",
                "natural deodorant",
                "natural deodorants",
                "deodorant stick",
                "deodorant sticks",
            ],

            "CANDLE": [
                "candle",
                "candles",
                "beeswax candle",
                "beeswax candles",
                "soy candle",
                "soy candles",
            ],

            "SOAP_ACCESSORY": [
                "soap saver",
                "soap saver pouch",
                "soap bag",
                "soap holder",
                "soap dish",
                "soap tin",
                "soap case",
                "soap box",
                "soap tray",
                "soap drain",
            ],
        }

        # Check longer/more-specific phrases first.
        ordered_categories = sorted(
            category_patterns.items(),
            key=lambda item: max(
                len(pattern.split())
                for pattern in item[1]
            ),
            reverse=True,
        )

        for category, patterns in ordered_categories:
            for pattern in patterns:
                normalized_pattern = self._normalize(pattern)

                if normalized_pattern in text:
                    return category

        return None
    def _find_real_titles(self, term: str) -> list[str]:
        normalized = self._normalize(term)

        if not normalized:
            return []

        words = [
            word
            for word in normalized.split()
            if len(word) >= 3
        ]

        if not words:
            return []

        def search_words(search_words: list[str]) -> list[str]:
            conditions = [
                "LOWER(title) LIKE ?"
                for _ in search_words
            ]

            parameters = [
                f"%{word}%"
                for word in search_words
            ]

            parameters.append(self.MAX_LISTINGS_TO_CHECK)

            query = f"""
                SELECT title
                FROM listings
                WHERE title IS NOT NULL
                  AND title != ''
                  AND {" AND ".join(conditions)}
                LIMIT ?
            """

            rows = self.repository.connection.execute(
                query,
                parameters,
            ).fetchall()

            return [
                str(row["title"]).strip()
                for row in rows
                if str(row["title"] or "").strip()
            ]

        titles = search_words(words)

        if titles:
            return titles

        if len(words) >= 3:
            pair_results = []

            for index, first_word in enumerate(words):
                for second_word in words[index + 1:]:
                    pair_titles = search_words([first_word, second_word])

                    if pair_titles:
                        pair_results.append(pair_titles)

            if pair_results:
                pair_results.sort(key=len, reverse=True)
                return pair_results[0]

        return []

    def _normalized_entropy(self, counts: Counter[str]) -> float:
        total = sum(counts.values())

        if total <= 0 or len(counts) <= 1:
            return 0.0

        import math

        entropy = 0.0

        for count in counts.values():
            probability = count / total
            entropy -= probability * math.log(probability)

        maximum = math.log(len(counts))

        if maximum == 0:
            return 0.0

        return entropy / maximum

    def _normalize(self, text: str) -> str:
        text = text.lower()
        text = re.sub(r"[^a-z0-9\s]+", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()


if __name__ == "__main__":
    analyzer = CandidateEvidenceAnalyzer()

    candidates = [
        {"term": "bath bomb", "times_seen": 53},
        {"term": "whipped tallow", "times_seen": 66},
        {"term": "for her", "times_seen": 366},
        {"term": "gift for her", "times_seen": 301},
        {"term": "makeup bag", "times_seen": 530},
        {"term": "soap dispenser", "times_seen": 69},
        {"term": "manuka honey", "times_seen": 67},
        {"term": "sterling silver", "times_seen": 254},
    ]

    try:
        for candidate in candidates:
            result = analyzer.analyze(candidate)

            print()
            print("=" * 90)
            print(f"TERM: {result['term']}")
            print(f"TIMES SEEN: {result['times_seen']}")
            print(f"TITLES CHECKED: {result['titles_checked']}")
            print(f"CLASSIFIED: {result['classified_count']}")
            print(f"PRODUCT COHERENCE: {result['product_coherence']}")
            print(f"UNKNOWN RATIO: {result['unknown_ratio']}")
            print(f"CATEGORY SPREAD: {result['category_spread']}")
            print(f"CATEGORY ENTROPY: {result['category_entropy']}")
            print(f"DOMINANT CATEGORY: {result['dominant_category']}")
            print(f"DISTRIBUTION: {result['category_distribution']}")

            print("TITLES:")

            for item in result["titles"]:
                print(
                    f"  [{item['category']:<15}] "
                    f"{item['confidence']:.3f} | "
                    f"{item['title']}"
                )

    finally:
        analyzer.close()

