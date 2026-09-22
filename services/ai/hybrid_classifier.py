from __future__ import annotations

from typing import Any

from services.ai.learned_classifier import LearnedClassifier
from services.ai.product_classifier import classify_title
from services.ai.semantic_prototype_classifier import SemanticPrototypeClassifier
from database.classification_learning_repository import ClassificationLearningRepository
from services.ai.semantic_example_repository import SemanticExampleRepository


class HybridClassifier:
    """
    Combine deterministic, approved learned, and semantic classification.

    Priority:
    1. Stable deterministic classification.
    2. Explicitly approved learned knowledge.
    3. Semantic prototype classification when confidently classified.

    Semantic classification never overrides a non-OTHER deterministic result.
    """

    def __init__(self, database_path: str) -> None:
        self.learned_classifier = LearnedClassifier(database_path)
        self.semantic_classifier = SemanticPrototypeClassifier(database_path)
        self.semantic_example_repository = SemanticExampleRepository(database_path)
        self.learning_repository = ClassificationLearningRepository(database_path)

    def classify(self, title: str) -> Any:
        """
        Classify a title using the hybrid classification pipeline.
        """

        deterministic_result = classify_title(title)

        # Stable deterministic classification always has priority.
        if deterministic_result.product_type != "OTHER":
            return deterministic_result

        # Check explicitly approved learned knowledge.
        learned_result = self.learned_classifier.classify(title)

        if learned_result is not None:
            return {
                "product_type": learned_result["product_type"],
                "confidence": learned_result["confidence"],
                "source": learned_result["source"],
                "matched_term": learned_result["matched_term"],
                "times_seen": learned_result["times_seen"],
                "analysis_count": learned_result["analysis_count"],
                "deterministic_result": deterministic_result.as_dict(),
                "alternatives": learned_result["alternatives"],
            }

        # Finally, use semantic prototypes for previously unknown titles.
        semantic_example = self.semantic_example_repository.get_approved_example_by_title(title)
        semantic_text = semantic_example.get("semantic_text") if semantic_example else None

        semantic_result = self.semantic_classifier.classify(
            title,
            semantic_text=semantic_text,
        )

        if semantic_result["decision"] == "CONFIDENT":
            self.learning_repository.record_ai_proposal(

                candidate=title.strip(),
                proposed_category=semantic_result["product_type"],
                confidence=semantic_result["confidence"],
                reason=(
                    "Confident semantic prototype classification "
                    "for a title previously classified as OTHER."
                ),
                examples=[title.strip()],
            )
            self.learning_repository.increment_ai_analysis_count(
                candidate=title.strip(),
                proposed_category=semantic_result["product_type"],
            )

            return {
                "product_type": semantic_result["product_type"],
                "confidence": semantic_result["confidence"],
                "source": semantic_result["source"],
                "top_score": semantic_result["top_score"],
                "second_score": semantic_result["second_score"],
                "margin": semantic_result["margin"],
                "decision": semantic_result["decision"],
                "alternatives": semantic_result["alternatives"],
                "scores": semantic_result["scores"],
                "example_count": semantic_result["example_count"],
                "deterministic_result": deterministic_result.as_dict(),
                "learned_result": None,
            }

        # Do not force ambiguous or low-confidence semantic results.
        return deterministic_result

    def close(self) -> None:
        self.learned_classifier.close()
