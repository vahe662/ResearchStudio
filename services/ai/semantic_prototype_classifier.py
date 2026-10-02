from __future__ import annotations

import json
import math
import os
import sys
from collections import defaultdict
from typing import Any

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from services.ai.embedding_provider import EmbeddingProvider
from services.ai.semantic_example_repository import SemanticExampleRepository


class SemanticPrototypeClassifier:
    MIN_CONFIDENCE = 0.60
    CONFIDENT_SCORE = 0.70
    CONFIDENT_MARGIN = 0.05

    def __init__(
        self,
        database_path: str,
        embedding_provider: EmbeddingProvider | None = None,
    ):
        self.repository = SemanticExampleRepository(database_path)
        self.embedding_provider = embedding_provider or EmbeddingProvider(
            model="embeddinggemma"
        )

    @staticmethod
    def _average_vectors(
        vectors: list[list[float]],
    ) -> list[float]:
        if not vectors:
            raise ValueError("Cannot average an empty vector list.")

        dimensions = len(vectors[0])

        if dimensions == 0:
            raise ValueError("Vectors cannot be empty.")

        for vector in vectors:
            if len(vector) != dimensions:
                raise ValueError("All vectors must have the same dimensions.")

        averaged = [
            sum(vector[index] for vector in vectors) / len(vectors)
            for index in range(dimensions)
        ]

        magnitude = math.sqrt(
            sum(value * value for value in averaged)
        )

        if magnitude == 0:
            raise ValueError("Average vector has zero magnitude.")

        return [
            value / magnitude
            for value in averaged
        ]

    @staticmethod
    def _cosine_similarity(
        first: list[float],
        second: list[float],
    ) -> float:
        if len(first) != len(second):
            raise ValueError("Vectors must have equal dimensions.")

        first_magnitude = math.sqrt(
            sum(value * value for value in first)
        )
        second_magnitude = math.sqrt(
            sum(value * value for value in second)
        )

        if first_magnitude == 0 or second_magnitude == 0:
            return 0.0

        dot_product = sum(
            first_value * second_value
            for first_value, second_value in zip(first, second)
        )

        return dot_product / (
            first_magnitude * second_magnitude
        )

    @staticmethod
    def _load_embedding(raw_embedding: str) -> list[float]:
        vector = json.loads(raw_embedding)

        if not isinstance(vector, list) or not vector:
            raise ValueError("Stored embedding is invalid.")

        return [float(value) for value in vector]

    def build_prototypes(self) -> dict[str, dict[str, Any]]:
        examples = self.repository.get_examples_by_quality_status("validated")

        grouped: dict[str, list[list[float]]] = defaultdict(list)
        counts: dict[str, int] = defaultdict(int)

        for example in examples:
            raw_embedding = example.get("embedding")

            if not raw_embedding:
                continue

            category = example["category"]

            try:
                vector = self._load_embedding(raw_embedding)
            except (TypeError, ValueError, json.JSONDecodeError):
                continue

            grouped[category].append(vector)
            counts[category] += 1

        prototypes: dict[str, dict[str, Any]] = {}

        for category, vectors in grouped.items():
            prototypes[category] = {
                "vector": self._average_vectors(vectors),
                "example_count": counts[category],
            }

        return prototypes

    def _rank_individual_examples(
        self,
        query_vector: list[float],
        examples: list[dict[str, Any]],
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        ranked: list[dict[str, Any]] = []

        for example in examples:
            raw_embedding = example.get("embedding")

            if not raw_embedding:
                continue

            try:
                vector = self._load_embedding(raw_embedding)
                score = self._cosine_similarity(
                    query_vector,
                    vector,
                )
            except (TypeError, ValueError, json.JSONDecodeError):
                continue

            ranked.append(
                {
                    "title": example.get("title", ""),
                    "category": example.get("category", ""),
                    "source": example.get("source", ""),
                    "score": round(score, 4),
                }
            )

        ranked.sort(
            key=lambda item: item["score"],
            reverse=True,
        )

        return ranked[:limit]

    def _build_individual_category_scores(
        self,
        query_vector: list[float],
        examples: list[dict[str, Any]],
    ) -> dict[str, float]:
        category_scores: dict[str, list[float]] = defaultdict(list)

        for example in examples:
            raw_embedding = example.get("embedding")

            if not raw_embedding:
                continue

            category = str(example.get("category") or "").strip()

            if not category:
                continue

            try:
                vector = self._load_embedding(raw_embedding)
                score = self._cosine_similarity(
                    query_vector,
                    vector,
                )
            except (TypeError, ValueError, json.JSONDecodeError):
                continue

            category_scores[category].append(score)

        return {
            category: max(scores)
            for category, scores in category_scores.items()
            if scores
        }

    def _rank_learned_concepts(
        self,
        query_vector: list[float],
        concepts: list[dict[str, Any]],
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        ranked: list[dict[str, Any]] = []

        for concept in concepts:
            raw_embedding = concept.get("embedding")

            if not raw_embedding:
                continue

            try:
                vector = self._load_embedding(raw_embedding)
                score = self._cosine_similarity(
                    query_vector,
                    vector,
                )
            except (TypeError, ValueError, json.JSONDecodeError):
                continue

            ranked.append(
                {
                    "title": concept.get("title", ""),
                    "category": concept.get("category", ""),
                    "source": concept.get("source", ""),
                    "source_confidence": float(
                        concept.get("source_confidence") or 0.0
                    ),
                    "score": round(score, 4),
                }
            )

        ranked.sort(
            key=lambda item: item["score"],
            reverse=True,
        )

        return ranked[:limit]


    def classify(
        self,
        title: str,
        semantic_text: str | None = None,
        prototypes: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if not title or not title.strip():
            raise ValueError("title must not be empty.")

        if prototypes is None:
            prototypes = self.build_prototypes()

        if not prototypes:
            return {
                "product_type": "OTHER",
                "confidence": 0.0,
                "top_score": 0.0,
                "second_score": 0.0,
                "margin": 0.0,
                "decision": "LOW_CONFIDENCE",
                "source": "semantic_prototype",
                "scores": {},
                "alternatives": [],
                "example_count": 0,
            }

        query_text = semantic_text.strip() if semantic_text else title
        query_vector = self.embedding_provider.embed(query_text)

        ranked: list[tuple[str, float]] = []

        for category, prototype in prototypes.items():
            score = self._cosine_similarity(
                query_vector,
                prototype["vector"],
            )
            ranked.append((category, score))

        ranked.sort(
            key=lambda item: item[1],
            reverse=True,
        )

        best_category, best_score = ranked[0]

        second_score = ranked[1][1] if len(ranked) > 1 else 0.0
        margin = best_score - second_score

        if best_score < self.MIN_CONFIDENCE:
            decision = "LOW_CONFIDENCE"
        elif (
            best_score >= self.CONFIDENT_SCORE
            and margin >= self.CONFIDENT_MARGIN
        ):
            decision = "CONFIDENT"
        else:
            decision = "AMBIGUOUS"

        learned_concept_match = None

        if decision != "CONFIDENT":
            learned_concepts = (
                self.repository.get_approved_learned_concepts()
            )

            learned_ranked = self._rank_learned_concepts(
                query_vector,
                learned_concepts,
            )

            if learned_ranked:
                candidate = learned_ranked[0]
                candidate_category = candidate["category"]
                candidate_score = candidate["score"]

                prototype_category_score = next(
                    (
                        score
                        for category, score in ranked
                        if category == candidate_category
                    ),
                    0.0,
                )

                if (
                    candidate_score >= self.MIN_CONFIDENCE
                    and candidate_score > prototype_category_score
                ):
                    learned_concept_match = candidate

        if learned_concept_match is not None:
            learned_category = learned_concept_match["category"]

            return {
                "product_type": learned_category,
                "confidence": learned_concept_match["score"],
                "top_score": learned_concept_match["score"],
                "second_score": round(second_score, 4),
                "margin": round(margin, 4),
                "decision": "CONFIDENT",
                "source": "learned_concept",
                "scores": {
                    category: round(score, 4)
                    for category, score in ranked
                },
                "alternatives": [
                    {
                        "product_type": category,
                        "confidence": round(score, 4),
                    }
                    for category, score in ranked[1:4]
                ],
                "example_count": 1,
                "learned_concept": learned_concept_match,
                "prototype_result": {
                    "product_type": best_category,
                    "confidence": round(best_score, 4),
                    "decision": decision,
                },
            }

        return {
            "product_type": best_category,
            "confidence": round(best_score, 4),
            "top_score": round(best_score, 4),
            "second_score": round(second_score, 4),
            "margin": round(margin, 4),
            "decision": decision,
            "source": "semantic_prototype",
            "scores": {
                category: round(score, 4)
                for category, score in ranked
            },
            "alternatives": [
                {
                    "product_type": category,
                    "confidence": round(score, 4),
                }
                for category, score in ranked[1:4]
            ],
            "example_count": prototypes[best_category]["example_count"],
        }


if __name__ == "__main__":
    from database.database import DATABASE

    classifier = SemanticPrototypeClassifier(DATABASE)
    prototypes = classifier.build_prototypes()

    print("SEMANTIC PROTOTYPES")
    print(f"Categories: {len(prototypes)}")

    for category, prototype in sorted(prototypes.items()):
        print(
            f"{category}: "
            f"{prototype['example_count']} examples"
        )
