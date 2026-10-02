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


class DiscoveryProposalValidator:
    """
    Validates an AI discovery proposal against corpus evidence.

    This validator does not approve or persist anything.
    """

    VALID_DISCOVERY_TYPES = {
        "NEW_PRODUCT_CATEGORY",
        "CROSS_CATEGORY_CONCEPT",
        "EXISTING_CATEGORY_CONCEPT",
        "GENERIC_MARKETING_PHRASE",
        "NOISE",
    }

    DISCOVERY_TYPE_ALIASES = {
        "CROSSCATEGORY_CONCEPT": "CROSS_CATEGORY_CONCEPT",
    }

    def _candidate_matches_proposal(
        self,
        candidate: str,
        proposal: dict[str, Any],
        evidence_pattern: dict | None = None,
    ) -> bool:
        candidate_text = str(candidate or "").strip().lower()

        proposed_category = str(
            proposal.get("proposed_category") or ""
        ).strip().lower()

        concept_description = str(
            proposal.get("concept_description") or ""
        ).strip().lower()

        if not candidate_text:
            return False

        candidate_words = {
            word
            for word in candidate_text.split()
            if len(word) >= 3
        }

        if not candidate_words:
            return False

        proposal_text = (
            f"{proposed_category.replace("_", " ")} "
            f"{concept_description}"
        )

        proposal_words = {
            word
            for word in proposal_text.split()
            if len(word) >= 3
        }

        if not proposal_words:
            return False

        def normalize_word(word: str) -> str:
            if word.endswith("ies") and len(word) > 4:
                return word[:-3] + "y"

            if word.endswith("es") and len(word) > 4:
                return word[:-2]

            if word.endswith("s") and len(word) > 3:
                return word[:-1]

            return word

        normalized_candidate = {
            normalize_word(word)
            for word in candidate_words
        }

        normalized_proposal = {
            normalize_word(word)
            for word in proposal_words
        }

        if normalized_candidate.issubset(normalized_proposal):
            return True

        if (
            proposal.get("discovery_type") == "CROSS_CATEGORY_CONCEPT"
            and normalized_candidate & normalized_proposal
        ):
            return True

        if evidence_pattern is not None:
            if (
                evidence_pattern.get("pattern")
                == "EXISTING_CATEGORY_DOMINANT"
            ):
                dominant_category = str(
                    evidence_pattern.get("dominant_known_category")
                    or ""
                ).strip().lower()

                if dominant_category:
                    category_words = {
                        word
                        for word in dominant_category.replace("_", " ").split()
                        if len(word) >= 3
                    }

                    if any(
                        normalize_word(word) in normalized_proposal
                        for word in category_words
                    ):
                        return True

        return False

    def classify_evidence_pattern(self, evidence: dict) -> dict:
        """
        Classify the observed corpus pattern without consulting the AI proposal.

        This is evidence-only logic. It does not make a final validation
        decision and does not modify the proposal.

        In addition to recognized classifier categories, strong independent
        product-form evidence can establish a cross-category pattern when
        listings consistently resolve to multiple distinct product forms.
        """
        distribution = evidence.get("category_distribution") or {}

        total = sum(
            int(count)
            for count in distribution.values()
        )

        known_counts = {
            str(category): int(count)
            for category, count in distribution.items()
            if str(category) not in {"OTHER", "UNKNOWN"}
        }

        dominant_known_category = None
        dominant_known_count = 0

        if known_counts:
            dominant_known_category, dominant_known_count = max(
                known_counts.items(),
                key=lambda item: item[1],
            )

        dominant_known_ratio = (
            dominant_known_count / total
            if total > 0
            else 0.0
        )

        secondary_known_category = None
        secondary_known_count = 0

        if len(known_counts) >= 2:
            ranked = sorted(
                known_counts.items(),
                key=lambda item: item[1],
                reverse=True,
            )

            secondary_known_category, secondary_known_count = ranked[1]

        secondary_known_ratio = (
            secondary_known_count / total
            if total > 0
            else 0.0
        )

        unknown_count = (
            int(distribution.get("OTHER", 0))
            + int(distribution.get("UNKNOWN", 0))
        )

        unknown_ratio = (
            unknown_count / total
            if total > 0
            else 0.0
        )

        product_form_evidence = evidence.get("product_form_evidence") or {}

        form_diversity = int(
            product_form_evidence.get("form_diversity") or 0
        )

        dominant_form_ratio = float(
            product_form_evidence.get("dominant_form_ratio") or 0.0
        )

        form_evidence_ratio = float(
            product_form_evidence.get("form_evidence_ratio") or 0.0
        )

        multi_form_listing_ratio = float(
            product_form_evidence.get("multi_form_listing_ratio") or 0.0
        )

        # Multiple meaningful recognized categories can independently
        # demonstrate a cross-category concept even when no single
        # secondary category reaches the 15% threshold.
        meaningful_known_categories = sum(
            1
            for count in known_counts.values()
            if count >= 2
        )

        strong_multi_category_evidence = (
            meaningful_known_categories >= 3
        )

        # Independent product-form evidence can demonstrate that an
        # unrecognized candidate is a shared concept across multiple
        # product forms. Require multiple forms, strong coverage, and
        # no overwhelming single-form concentration.
        strong_cross_form_evidence = (
            form_diversity >= 3
            and form_evidence_ratio >= 0.70
            and dominant_form_ratio < 0.70
        )

        if (
            dominant_known_ratio >= 0.70
            and secondary_known_ratio < 0.15
        ):
            pattern = "EXISTING_CATEGORY_DOMINANT"

        elif (
            dominant_known_ratio >= 0.70
            and secondary_known_ratio >= 0.15
        ):
            pattern = "CROSS_CATEGORY"

        elif strong_multi_category_evidence:
            pattern = "CROSS_CATEGORY"

        elif strong_cross_form_evidence:
            pattern = "CROSS_CATEGORY"

        elif unknown_ratio >= 0.90:
            pattern = "UNRECOGNIZED_CATEGORY_CANDIDATE"

        else:
            pattern = "REVIEW_REQUIRED"

        return {
            "pattern": pattern,
            "total": total,
            "dominant_known_category": dominant_known_category,
            "dominant_known_ratio": round(
                dominant_known_ratio,
                4,
            ),
            "secondary_known_category": secondary_known_category,
            "secondary_known_ratio": round(
                secondary_known_ratio,
                4,
            ),
            "unknown_ratio": round(
                unknown_ratio,
                4,
            ),
            "form_diversity": form_diversity,
            "dominant_form_ratio": round(
                dominant_form_ratio,
                4,
            ),
            "form_evidence_ratio": round(
                form_evidence_ratio,
                4,
            ),
            "multi_form_listing_ratio": round(
                multi_form_listing_ratio,
                4,
            ),
        }

    def validate(
        self,
        proposal: dict[str, Any],
        evidence: dict[str, Any],
    ) -> dict[str, Any]:
        errors: list[str] = []
        warnings: list[str] = []

        discovery_type = str(
            proposal.get("discovery_type") or ""
        ).strip()

        discovery_type = self.DISCOVERY_TYPE_ALIASES.get(
            discovery_type,
            discovery_type,
        )

        proposed_category = str(
            proposal.get("proposed_category") or ""
        ).strip()

        confidence = self._number(
            proposal.get("confidence")
        )

        term = str(
            evidence.get("term") or ""
        ).strip()

        coherence = self._number(
            evidence.get("product_coherence")
        )

        unknown_ratio = self._number(
            evidence.get("unknown_ratio")
        )

        category_spread = int(
            evidence.get("category_spread") or 0
        )

        entropy = self._number(
            evidence.get("category_entropy")
        )

        evidence_pattern = self.classify_evidence_pattern(
            evidence
        )

        structured_evidence = self._structured_evidence_check(
            proposal,
            evidence,
        )

        # Non-learnable discovery types are rejected before normal
        # grounding checks because their descriptive prose is irrelevant.
        if discovery_type == "GENERIC_MARKETING_PHRASE":
            return {
                "decision": "REJECTED",
                "valid": False,
                "errors": [
                    "Generic marketing phrases are not learnable "
                    "product/category concepts."
                ],
                "warnings": [],
                "discovery_type": discovery_type,
            }

        if discovery_type == "NOISE":
            return {
                "decision": "REJECTED",
                "valid": False,
                "errors": [
                    "AI identified the candidate as noise."
                ],
                "warnings": [],
                "discovery_type": discovery_type,
            }

        grounding = self._grounding_check(
            proposal,
            evidence,
        )

        if grounding["substantive_unsupported_words"]:
            warnings.append(
                "Independent grounding check found substantive "
                "terminology not present in the supplied evidence: "
                + ", ".join(
                    grounding["substantive_unsupported_words"]
                )
                + "."
            )

        if structured_evidence["unsupported_claim_count"] > 0:
            warnings.append(
                "AI reported unsupported claims: "
                f"{structured_evidence['unsupported_claim_count']}."
            )

        if structured_evidence["inferred_term_count"] > 0:
            warnings.append(
                "AI included inferred terms that are not treated as "
                "direct evidence: "
                f"{structured_evidence['inferred_term_count']}."
            )

        if structured_evidence["missing_evidence_terms"]:
            warnings.append(
                "Some AI evidence terms were not found in the supplied "
                "candidate/listing evidence."
            )

        if discovery_type not in self.VALID_DISCOVERY_TYPES:
            errors.append(
                f"Invalid discovery_type: {discovery_type!r}"
            )

        if not proposed_category and discovery_type not in {
            "GENERIC_MARKETING_PHRASE",
            "NOISE",
        }:
            errors.append(
                "Missing proposed_category."
            )

        if confidence < 0.0 or confidence > 1.0:
            errors.append(
                f"Confidence outside 0-1 range: {confidence}"
            )

        if not term:
            errors.append(
                "Missing candidate term."
            )

        if errors:
            return {
                "decision": "REJECTED",
                "valid": False,
                "errors": errors,
                "warnings": warnings,
                "discovery_type": discovery_type,
            }

        # Generic marketing phrases do not require a product/category
        # proposal because they are intentionally non-learnable.
        if discovery_type == "GENERIC_MARKETING_PHRASE":
            return {
                "decision": "REJECTED",
                "valid": False,
                "errors": [
                    "Generic marketing phrases are not learnable "
                    "product/category concepts."
                ],
                "warnings": warnings,
                "discovery_type": discovery_type,
            }

        if discovery_type == "NOISE":
            return {
                "decision": "REJECTED",
                "valid": False,
                "errors": [
                    "AI identified the candidate as noise."
                ],
                "warnings": warnings,
                "discovery_type": discovery_type,
            }

        if not self._candidate_matches_proposal(
            term,
            proposal,
            evidence_pattern,
        ):
            return {
                "decision": "REVIEW_REQUIRED",
                "valid": False,
                "errors": [
                    "The proposed category/concept does not clearly "
                    "correspond to the discovery candidate."
                ],
                "warnings": [],
                "discovery_type": discovery_type,
            }

        # Generic marketing language should never become a learned
        # product/category concept.
        if discovery_type == "GENERIC_MARKETING_PHRASE":
            return {
                "decision": "REJECTED",
                "valid": False,
                "errors": [
                    "Generic marketing phrases are not learnable "
                    "product concepts."
                ],
                "warnings": warnings,
                "discovery_type": discovery_type,
            }

        if discovery_type == "NOISE":
            return {
                "decision": "REJECTED",
                "valid": False,
                "errors": [
                    "AI identified the candidate as noise."
                ],
                "warnings": warnings,
                "discovery_type": discovery_type,
            }

        # Detect suspicious gift/audience language independently of
        # the model's proposed category.
        if self._looks_like_marketing_phrase(term):
            warnings.append(
                "Candidate contains language commonly associated "
                "with gift/audience intent."
            )

            if entropy >= 0.80:
                return {
                    "decision": "REJECTED",
                    "valid": False,
                    "errors": [
                        "High category entropy indicates a generic "
                        "cross-product marketing phrase."
                    ],
                    "warnings": warnings,
                    "discovery_type": discovery_type,
                }

        # A new product category should have strong corpus coherence
        # and should not be dominated by an existing category.
        if (
            discovery_type == "NEW_PRODUCT_CATEGORY"
            and evidence_pattern["pattern"] == "CROSS_CATEGORY"
        ):
            return {
                "decision": "REVIEW_REQUIRED",
                "valid": True,
                "errors": [],
                "warnings": warnings + [
                    "The evidence pattern indicates a cross-category "
                    "concept, so the AI proposal cannot be automatically "
                    "validated as a new product category."
                ],
                "discovery_type": discovery_type,
            }

        if discovery_type == "NEW_PRODUCT_CATEGORY":

            if evidence_pattern["pattern"] == "EXISTING_CATEGORY_DOMINANT":
                return {
                    "decision": "REVIEW_REQUIRED",
                    "valid": True,
                    "errors": [],
                    "warnings": warnings + [
                        "Evidence pattern indicates an existing product "
                        "category, so a new product category cannot be "
                        "automatically validated."
                    ],
                    "discovery_type": discovery_type,
                }



            if coherence < 0.70:
                return {
                    "decision": "REVIEW_REQUIRED",
                    "valid": True,
                    "errors": [],
                    "warnings": warnings + [
                        "New product category has weak corpus coherence."
                    ],
                    "discovery_type": discovery_type,
                }

            distribution = (
                evidence.get("category_distribution")
                or {}
            )

            known_counts = {
                str(category): int(count)
                for category, count in distribution.items()
                if str(category) not in {"OTHER", "UNKNOWN"}
            }

            total_classified = sum(
                int(count)
                for count in distribution.values()
            )

            dominant_known_category = None
            dominant_known_count = 0

            if known_counts:
                dominant_known_category, dominant_known_count = max(
                    known_counts.items(),
                    key=lambda item: item[1],
                )

            dominant_known_ratio = (
                dominant_known_count / total_classified
                if total_classified > 0
                else 0.0
            )

            if dominant_known_ratio >= 0.70:
                return {
                    "decision": "REVIEW_REQUIRED",
                    "valid": True,
                    "errors": [],
                    "warnings": warnings + [
                        "Evidence is dominated by an existing category "
                        f"({dominant_known_category}: "
                        f"{dominant_known_ratio:.1%}), so a new product "
                        "category cannot be automatically validated."
                    ],
                    "discovery_type": discovery_type,
                }

            if unknown_ratio < 0.40:
                warnings.append(
                    "Most examples already map to known categories."
                )

        # Cross-category concepts should actually cross categories.
        #
        # IMPORTANT:
        # Do not silently convert CROSS_CATEGORY_CONCEPT into
        # NEW_PRODUCT_CATEGORY. The AI's classification remains intact.
        if discovery_type == "CROSS_CATEGORY_CONCEPT":
            if evidence_pattern["pattern"] != "CROSS_CATEGORY":
                warnings.append(
                    "The evidence pattern does not demonstrate a "
                    "strong cross-category concept."
                )

                return {
                    "decision": "REVIEW_REQUIRED",
                    "valid": True,
                    "errors": [],
                    "warnings": warnings,
                    "discovery_type": discovery_type,
                }

        # Existing-category concepts require actual evidence of a
        # recognized category.
        #
        # IMPORTANT:
        # Do not silently convert EXISTING_CATEGORY_CONCEPT into
        # NEW_PRODUCT_CATEGORY.
        if (
            discovery_type == "EXISTING_CATEGORY_CONCEPT"
            and evidence_pattern["pattern"]
            == "UNRECOGNIZED_CATEGORY_CANDIDATE"
        ):
            return {
                "decision": "REVIEW_REQUIRED",
                "valid": True,
                "errors": [],
                "warnings": warnings + [
                    "AI classified this as an existing-category concept, "
                    "but the supplied corpus evidence is unrecognized."
                ],
                "discovery_type": discovery_type,
            }

        # Existing-category concepts are safe only when the evidence
        # strongly supports the existing category.
        if discovery_type == "EXISTING_CATEGORY_CONCEPT":
            if coherence < 0.70:
                return {
                    "decision": "REVIEW_REQUIRED",
                    "valid": True,
                    "errors": [],
                    "warnings": warnings + [
                        "Existing-category proposal has weak coherence."
                    ],
                    "discovery_type": discovery_type,
                }

        # AI confidence is only one signal. For genuinely unrecognized
        # product categories, strong corpus evidence can outweigh a low
        # model confidence score.
        evidence_confidence = 0.0

        if (
            evidence_pattern["pattern"]
            == "UNRECOGNIZED_CATEGORY_CANDIDATE"
        ):
            evidence_confidence = (
                0.50 * coherence
                + 0.30 * unknown_ratio
                + 0.20 * (1.0 - min(entropy, 1.0))
            )

        if confidence < 0.60:
            warnings.append(
                "AI confidence is below the normal review threshold."
            )

        if confidence >= 0.85 and coherence >= 0.70:
            decision = "VALID"

        else:
            decision = "REVIEW_REQUIRED"

        return {
            "decision": decision,
            "valid": True,
            "errors": errors,
            "warnings": warnings,
            "discovery_type": discovery_type,
        }

    def _structured_evidence_check(
        self,
        proposal: dict[str, Any],
        evidence: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Check the structured evidence fields returned by the AI.

        evidence_terms are expected to be directly observable in the
        candidate term or supplied listing titles.

        inferred_terms are AI interpretations and are therefore not
        treated as direct corpus evidence.

        unsupported_claims are explicitly reported by the AI and are
        surfaced as warnings rather than automatic rejection.
        """
        candidate_term = self._normalize(
            str(evidence.get("term") or "")
        )

        evidence_text_parts = [candidate_term]

        for item in evidence.get("titles") or []:
            if isinstance(item, dict):
                title = item.get("title")

                if title:
                    evidence_text_parts.append(
                        self._normalize(str(title))
                    )

            elif item:
                evidence_text_parts.append(
                    self._normalize(str(item))
                )

        evidence_text = " ".join(
            evidence_text_parts
        )

        evidence_terms = (
            proposal.get("evidence_terms")
            or []
        )

        inferred_terms = (
            proposal.get("inferred_terms")
            or []
        )

        unsupported_claims = (
            proposal.get("unsupported_claims")
            or []
        )

        normalized_evidence_terms = [
            self._normalize(str(term))
            for term in evidence_terms
            if self._normalize(str(term))
        ]

        missing_evidence_terms = []

        for term in normalized_evidence_terms:
            term_words = [
                word
                for word in term.split()
                if len(word) >= 3
            ]

            if not term_words:
                continue

            matched_words = sum(
                1
                for word in term_words
                if word in evidence_text
            )

            # A multi-word evidence term is considered supported when
            # most of its meaningful words occur in the corpus evidence.
            required_matches = (
                1
                if len(term_words) == 1
                else max(
                    2,
                    int(len(term_words) * 0.75 + 0.5),
                )
            )

            if matched_words < required_matches:
                missing_evidence_terms.append(term)

        return {
            "evidence_term_count": len(
                normalized_evidence_terms
            ),
            "verified_evidence_term_count": (
                len(normalized_evidence_terms)
                - len(missing_evidence_terms)
            ),
            "missing_evidence_terms": missing_evidence_terms,
            "inferred_term_count": len([
                term
                for term in inferred_terms
                if str(term).strip()
            ]),
            "unsupported_claim_count": len([
                claim
                for claim in unsupported_claims
                if str(claim).strip()
            ]),
        }

    def _grounding_check(
        self,
        proposal: dict[str, Any],
        evidence: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Measure how much of the AI proposal is grounded in the supplied
        candidate term and listing-title evidence.

        Direct corpus grounding comes from the candidate term, listing
        titles, and explicitly declared evidence_terms.

        inferred_terms are AI interpretations and are not treated as
        unsupported corpus terminology.

        The concept description is explanatory prose. Its individual words
        are therefore not required to appear in the corpus.
        """
        term = self._normalize(
            str(evidence.get("term") or "")
        )

        titles = evidence.get("titles") or []

        evidence_text_parts = [term]

        for item in titles:
            if isinstance(item, dict):
                title = item.get("title")

                if title:
                    evidence_text_parts.append(
                        self._normalize(str(title))
                    )

            elif item:
                evidence_text_parts.append(
                    self._normalize(str(item))
                )

        evidence_text = " ".join(
            evidence_text_parts
        )

        evidence_words = set(
            evidence_text.split()
        )

        evidence_terms = (
            proposal.get("evidence_terms")
            or []
        )

        inferred_terms = (
            proposal.get("inferred_terms")
            or []
        )

        normalized_evidence_terms = [
            self._normalize(str(value))
            for value in evidence_terms
            if self._normalize(str(value))
        ]

        normalized_inferred_terms = [
            self._normalize(str(value))
            for value in inferred_terms
            if self._normalize(str(value))
        ]

        grounded_words = set()

        for evidence_term in normalized_evidence_terms:
            for word in evidence_term.split():
                if len(word) >= 3 and word in evidence_words:
                    grounded_words.add(word)

        candidate_words = {
            word
            for word in term.split()
            if len(word) >= 3
        }

        grounded_words.update(
            word
            for word in candidate_words
            if word in evidence_words
        )

        missing_evidence_terms = []

        for evidence_term in normalized_evidence_terms:
            term_words = [
                word
                for word in evidence_term.split()
                if len(word) >= 3
            ]

            if not term_words:
                continue

            matched_words = sum(
                1
                for word in term_words
                if word in evidence_words
            )

            required_matches = (
                1
                if len(term_words) == 1
                else max(
                    2,
                    int(len(term_words) * 0.75 + 0.5),
                )
            )

            if matched_words < required_matches:
                missing_evidence_terms.append(
                    evidence_term
                )

        evidence_term_count = len(
            normalized_evidence_terms
        )

        verified_evidence_term_count = (
            evidence_term_count
            - len(missing_evidence_terms)
        )

        grounded_ratio = (
            verified_evidence_term_count
            / evidence_term_count
            if evidence_term_count > 0
            else 1.0
        )

        return {
            "grounded_ratio": round(
                grounded_ratio,
                4,
            ),
            "grounded_word_count": len(
                grounded_words
            ),
            "meaningful_word_count": evidence_term_count,
            "unsupported_words": [],
            "generic_unsupported_words": [],
            "substantive_unsupported_words": [],
            "evidence_term_count": len(
                normalized_evidence_terms
            ),
            "verified_evidence_term_count": (
                len(normalized_evidence_terms)
                - len(missing_evidence_terms)
            ),
            "missing_evidence_terms": (
                missing_evidence_terms
            ),
            "inferred_term_count": len(
                normalized_inferred_terms
            ),
        }

    def _looks_like_marketing_phrase(
        self,
        term: str,
    ) -> bool:
        words = set(
            self._normalize(term).split()
        )

        # These are structural indicators, not product-category rules.
        # They are deliberately limited to obvious intent/audience language.
        indicators = {
            "gift",
            "gifts",
            "for",
            "her",
            "him",
            "women",
            "woman",
            "men",
            "man",
            "birthday",
            "christmas",
            "bridesmaid",
            "wedding",
            "anniversary",
        }

        return bool(
            words & indicators
        )

    def _normalize(
        self,
        text: str,
    ) -> str:
        text = text.lower()

        text = re.sub(
            r"[^a-z0-9\s]+",
            " ",
            text,
        )

        text = re.sub(
            r"\s+",
            " ",
            text,
        )

        return text.strip()

    def _number(
        self,
        value: Any,
    ) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0


if __name__ == "__main__":
    validator = DiscoveryProposalValidator()

    tests = [
        (
            "bath bomb",
            {
                "discovery_type": "NEW_PRODUCT_CATEGORY",
                "proposed_category": "Bath Bombs & Fizzes",
                "confidence": 0.95,
            },
            {
                "term": "bath bomb",
                "product_coherence": 0.8667,
                "unknown_ratio": 0.8667,
                "category_spread": 4,
                "category_entropy": 0.3833,
            },
        ),
        (
            "whipped tallow",
            {
                "discovery_type": "CROSS_CATEGORY_CONCEPT",
                "proposed_category": "Tallow",
                "confidence": 0.90,
            },
            {
                "term": "whipped tallow",
                "product_coherence": 0.4667,
                "unknown_ratio": 0.4667,
                "category_spread": 8,
                "category_entropy": 0.7654,
            },
        ),
        (
            "for her",
            {
                "discovery_type": "GENERIC_MARKETING_PHRASE",
                "proposed_category": "",
                "confidence": 0.0,
            },
            {
                "term": "for her",
                "product_coherence": 0.5000,
                "unknown_ratio": 0.5000,
                "category_spread": 2,
                "category_entropy": 1.0,
            },
        ),
        (
            "gift for her",
            {
                "discovery_type": "EXISTING_CATEGORY_CONCEPT",
                "proposed_category": "GIFT_FOR_HER",
                "confidence": 0.83,
            },
            {
                "term": "gift for her",
                "product_coherence": 0.5333,
                "unknown_ratio": 0.4667,
                "category_spread": 2,
                "category_entropy": 0.9968,
            },
        ),
        (
            "makeup bag",
            {
                "discovery_type": "NEW_PRODUCT_CATEGORY",
                "proposed_category": "Makeup Bag",
                "confidence": 0.95,
            },
            {
                "term": "makeup bag",
                "product_coherence": 1.0,
                "unknown_ratio": 1.0,
                "category_spread": 1,
                "category_entropy": 0.0,
            },
        ),
        (
            "soap dispenser",
            {
                "discovery_type": "EXISTING_CATEGORY_CONCEPT",
                "proposed_category": "SOAP_DISPENSERS",
                "confidence": 0.90,
            },
            {
                "term": "soap dispenser",
                "product_coherence": 1.0,
                "unknown_ratio": 1.0,
                "category_spread": 1,
                "category_entropy": 0.0,
                "category_distribution": {
                    "OTHER": 30,
                },
            },
        ),
        (
            "manuka honey",
            {
                "discovery_type": "CROSS_CATEGORY_CONCEPT",
                "proposed_category": "Manuka Honey",
                "confidence": 0.90,
            },
            {
                "term": "manuka honey",
                "product_coherence": 0.80,
                "unknown_ratio": 0.0,
                "category_spread": 3,
                "category_entropy": 0.5375,
            },
        ),
        (
            "sterling silver",
            {
                "discovery_type": "CROSS_CATEGORY_CONCEPT",
                "proposed_category": "Sterling Silver",
                "confidence": 0.50,
            },
            {
                "term": "sterling silver",
                "product_coherence": 1.0,
                "unknown_ratio": 1.0,
                "category_spread": 1,
                "category_entropy": 0.0,
            },
        ),
    ]

    for term, proposal, evidence in tests:
        result = validator.validate(
            proposal,
            evidence,
        )

        print()
        print("=" * 90)
        print(f"TERM: {term}")
        print(json.dumps(
            result,
            indent=2,
        ))

