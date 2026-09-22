from __future__ import annotations

import json
import re
from typing import Any

from database.classification_learning_repository import (
    ClassificationLearningRepository,
)


class LearnedClassifier:
    """
    Apply explicitly approved learned classification knowledge.

    This first version intentionally uses exact phrase matching.
    It does not modify the deterministic classifier.
    """

    def __init__(self, database_path: str) -> None:
        self.repository = ClassificationLearningRepository(database_path)

    @staticmethod
    def _parse_metadata(value: str | None) -> dict[str, Any]:
        if not value:
            return {}

        try:
            data = json.loads(value)
        except (TypeError, json.JSONDecodeError):
            return {}

        return data if isinstance(data, dict) else {}

    @staticmethod
    def _normalize(text: str) -> str:
        text = text.lower()
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    def classify(self, title: str) -> dict[str, Any] | None:
        """
        Return an approved learned classification when an exact
        approved phrase is present in the title.

        Returns None when no approved knowledge matches.
        """

        normalized_title = self._normalize(title)

        if not normalized_title:
            return None

        matches = []

        for row in self.repository.get_approved_knowledge():
            term = self._normalize(row["term"])

            if not term:
                continue

            metadata = self._parse_metadata(row["example_listing"])

            match_terms = [term]

            evidence_terms = metadata.get("evidence_terms", [])

            if isinstance(evidence_terms, list):
                for evidence_term in evidence_terms:
                    normalized_evidence_term = self._normalize(
                        str(evidence_term)
                    )

                    if (
                        normalized_evidence_term
                        and normalized_evidence_term not in match_terms
                    ):
                        match_terms.append(normalized_evidence_term)

            matched_term = None

            for match_term in match_terms:
                if re.search(
                    r"(?<!\w)" + re.escape(match_term) + r"(?!\w)",
                    normalized_title,
                ):
                    matched_term = match_term
                    break

            if matched_term is not None:
                matches.append(
                    {
                        "term": row["term"],
                        "category": row["category"],
                        "confidence": row["confidence"],
                        "knowledge_type": row["knowledge_type"],
                        "times_seen": row["times_seen"],
                        "analysis_count": row["analysis_count"],
                        "example_listing": row["example_listing"],
                        "metadata": self._parse_metadata(
                            row["example_listing"]
                        ),
                    }
                )

        if not matches:
            return None

        matches.sort(
            key=lambda item: (
                len(self._normalize(item["term"])),
                item["confidence"],
                item["times_seen"],
            ),
            reverse=True,
        )

        best = matches[0]

        metadata = best["metadata"]

        if not metadata:
            best_term = self._normalize(best["term"])

            for candidate in matches[1:]:
                candidate_metadata = candidate.get("metadata", {})
                candidate_examples = candidate_metadata.get("examples", [])

                if not isinstance(candidate_examples, list):
                    continue

                normalized_examples = {
                    self._normalize(str(example))
                    for example in candidate_examples
                }

                if best_term in normalized_examples:
                    metadata = candidate_metadata
                    break

        return {
            "product_type": best["category"],
            "confidence": best["confidence"],
            "source": "approved_learning",
            "matched_term": best["term"],
            "times_seen": best["times_seen"],
            "analysis_count": best["analysis_count"],
            "example_listing": best["example_listing"],
            "metadata": metadata,
            "alternatives": matches[1:],
        }

    def close(self) -> None:
        self.repository.close()

