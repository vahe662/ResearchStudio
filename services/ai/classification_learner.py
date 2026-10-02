from __future__ import annotations

import re

from database.classification_learning_repository import (
    ClassificationLearningRepository,
)
from services.ai.product_classifier import (
    ClassificationResult,
    PRODUCT_RULES,
    normalize_for_matching,
)


class ClassificationLearner:
    """Collect recurring classification evidence and discover unknown concepts."""

    _STOP_WORDS = {
        "and", "or", "the", "a", "an", "for", "with", "without",
        "of", "to", "in", "on", "by", "from", "new", "natural",
        "handmade", "handcrafted", "organic", "gift", "set", "sale",
        "best", "free", "small", "large",
    }

    def __init__(self, database_path: str) -> None:
        self.repository = ClassificationLearningRepository(database_path)
        self.repository.create_table()

    def observe(
        self,
        result: ClassificationResult,
        original_title: str = "",
    ) -> None:
        """Record known evidence and discover recurring unknown phrases."""
        title = original_title or result.normalized_title

        if result.product_type in {"REVIEW", "BUNDLE"}:
            return

        if result.product_type != "OTHER" and result.evidence:
            for evidence in result.evidence:
                evidence = evidence.strip()

                if not evidence:
                    continue

                self.repository.record_observation(
                    term=evidence,
                    category=result.product_type,
                    knowledge_type="classifier_evidence",
                    confidence=result.confidence,
                    example_listing=title,
                    commit=False,
                )

        self._observe_phrases(title, result)

    def _observe_phrases(
        self,
        title: str,
        result: ClassificationResult,
    ) -> None:
        text = normalize_for_matching(title)

        if not text:
            return

        words = re.findall(r"[a-z0-9][a-z0-9'-]*", text)

        for size in (2, 3):
            for index in range(len(words) - size + 1):
                phrase_words = words[index:index + size]

                if all(word in self._STOP_WORDS for word in phrase_words):
                    continue

                if any(len(word) < 3 for word in phrase_words):
                    continue

                phrase = " ".join(phrase_words).strip()

                if not phrase:
                    continue

                if result.product_type == "OTHER":
                    knowledge_type = "discovery_candidate"
                    category = "UNKNOWN"
                else:
                    knowledge_type = "candidate_phrase"
                    category = result.product_type

                self.repository.record_observation(
                    term=phrase,
                    category=category,
                    knowledge_type=knowledge_type,
                    confidence=result.confidence,
                    example_listing=title,
                    commit=False,
                )

    def get_pending(self, minimum_seen: int = 3):
        return self.repository.get_pending(minimum_seen)

    @staticmethod
    def known_classifier_evidence() -> set[str]:
        known: set[str] = set()

        for rules in PRODUCT_RULES.values():
            for rule in rules:
                evidence = str(rule.evidence).strip().lower()

                if evidence:
                    known.add(evidence)

        return known

    def get_candidate_phrases(self, minimum_seen: int = 3):
        rows = self.repository.get_pending(minimum_seen)

        return [
            row
            for row in rows
            if row["knowledge_type"] == "candidate_phrase"
            and len(row["term"].split()) >= 2
        ]

    def get_novel_candidates(self, minimum_seen: int = 3):
        known = self.known_classifier_evidence()

        rows = self.repository.get_pending(minimum_seen)

        return [
            row
            for row in rows
            if row["knowledge_type"] in {
                "candidate_phrase",
                "discovery_candidate",
            }
            and len(row["term"].split()) >= 2
            and row["term"].strip().lower() not in known
        ]

    def get_discovery_candidates(self, minimum_seen: int = 3):
        return [
            row
            for row in self.repository.get_pending(minimum_seen)
            if row["knowledge_type"] == "discovery_candidate"
            and row["category"] == "UNKNOWN"
            and len(row["term"].split()) >= 2
        ]

    def close(self) -> None:
        self.repository.close()

