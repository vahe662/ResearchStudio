from __future__ import annotations

import sqlite3
from collections import Counter
from typing import Any

from services.ai.product_classifier import classify_title


class SemanticCorpusBuilder:
    """Build a conservative semantic training corpus from existing listings."""

    EXCLUDED_CATEGORIES = {
        "OTHER",
        "BUNDLE",
        "REVIEW",
    }

    MIN_CONFIDENCE = 0.90

    def __init__(self, database_path: str) -> None:
        self.database_path = database_path

    def build(self) -> list[dict[str, Any]]:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row

        rows = connection.execute(
            """
            SELECT listing_id, title
            FROM listings
            WHERE title IS NOT NULL
              AND TRIM(title) != ''
            """
        ).fetchall()

        connection.close()

        corpus: list[dict[str, Any]] = []

        for row in rows:
            result = classify_title(row["title"])

            if result.product_type in self.EXCLUDED_CATEGORIES:
                continue

            if result.confidence < self.MIN_CONFIDENCE:
                continue

            corpus.append(
                {
                    "listing_id": row["listing_id"],
                    "title": row["title"],
                    "category": result.product_type,
                    "confidence": result.confidence,
                }
            )

        return corpus

    def summary(self) -> dict[str, Any]:
        corpus = self.build()

        counts = Counter(
            item["category"]
            for item in corpus
        )

        return {
            "total_examples": len(corpus),
            "categories": dict(
                sorted(
                    counts.items(),
                    key=lambda item: item[1],
                    reverse=True,
                )
            ),
        }
