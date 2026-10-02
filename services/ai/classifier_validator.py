from __future__ import annotations

from typing import Any

from services.ai.product_classifier import PRODUCT_PRIORITY


class ClassifierValidator:
    """
    Validate AI discovery proposals without changing classifier rules
    or automatically accepting new knowledge.
    """

    VALID_CATEGORIES = set(PRODUCT_PRIORITY) | {
        "OTHER",
        "NEW_CATEGORY",
    }

    MIN_CONFIDENCE_FOR_REVIEW = 0.60

    def validate(self, analysis: dict[str, Any]) -> dict[str, Any]:
        """
        Validate a DiscoveryAnalyzer result.

        This method does NOT persist anything and does NOT approve
        the proposed classification.
        """

        errors: list[str] = []
        warnings: list[str] = []

        if not isinstance(analysis, dict):
            return {
                "status": "REJECTED",
                "valid": False,
                "errors": ["Analysis result is not a dictionary."],
                "warnings": [],
                "proposal": None,
            }

        candidate = analysis.get("candidate")
        proposed_category = analysis.get("proposed_category")
        confidence = analysis.get("confidence")
        is_new_category = analysis.get("is_new_category")

        if not isinstance(candidate, str) or not candidate.strip():
            errors.append("Missing candidate phrase.")

        if not isinstance(proposed_category, str) or not proposed_category.strip():
            errors.append("Missing proposed category.")
        elif proposed_category not in self.VALID_CATEGORIES:
            errors.append(
                f"Unknown proposed category: {proposed_category}"
            )

        if not isinstance(confidence, (int, float)):
            errors.append("Confidence must be numeric.")
        elif not 0.0 <= float(confidence) <= 1.0:
            errors.append("Confidence must be between 0.0 and 1.0.")
        elif float(confidence) < self.MIN_CONFIDENCE_FOR_REVIEW:
            warnings.append(
                f"Low model confidence: {float(confidence):.2f}"
            )

        if not isinstance(is_new_category, bool):
            errors.append("is_new_category must be boolean.")

        if (
            isinstance(is_new_category, bool)
            and isinstance(proposed_category, str)
        ):
            if is_new_category and proposed_category != "NEW_CATEGORY":
                errors.append(
                    "New-category proposal must use NEW_CATEGORY."
                )

            if not is_new_category and proposed_category == "NEW_CATEGORY":
                errors.append(
                    "NEW_CATEGORY requires is_new_category=True."
                )

        alternatives = analysis.get("alternatives", [])

        if alternatives is None:
            alternatives = []

        if not isinstance(alternatives, list):
            errors.append("Alternatives must be a list.")
        else:
            for index, alternative in enumerate(alternatives):
                if not isinstance(alternative, dict):
                    errors.append(
                        f"Alternative {index} is not an object."
                    )
                    continue

                category = alternative.get("category")
                alt_confidence = alternative.get("confidence")

                if not isinstance(category, str):
                    errors.append(
                        f"Alternative {index} has no valid category."
                    )
                elif category not in self.VALID_CATEGORIES:
                    warnings.append(
                        f"Alternative {index} uses unknown category: "
                        f"{category}"
                    )

                if not isinstance(alt_confidence, (int, float)):
                    errors.append(
                        f"Alternative {index} confidence is not numeric."
                    )
                elif not 0.0 <= float(alt_confidence) <= 1.0:
                    errors.append(
                        f"Alternative {index} confidence is outside 0.0-1.0."
                    )

        if errors:
            status = "REJECTED"
        elif warnings:
            status = "REVIEW_REQUIRED"
        else:
            status = "VALID_FOR_REVIEW"

        return {
            "status": status,
            "valid": not errors,
            "errors": errors,
            "warnings": warnings,
            "proposal": {
                "candidate": candidate,
                "proposed_category": proposed_category,
                "confidence": confidence,
                "is_new_category": is_new_category,
                "reason": analysis.get("reason", ""),
                "alternatives": alternatives,
            },
        }
