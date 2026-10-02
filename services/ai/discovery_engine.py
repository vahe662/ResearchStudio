from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.classification_learning_repository import (
    ClassificationLearningRepository,
)
from services.ai.candidate_evidence_analyzer import (
    CandidateEvidenceAnalyzer,
)
from services.ai.discovery_proposal_validator import (
    DiscoveryProposalValidator,
)
from services.ai.evidence_aware_discovery_analyzer import (
    EvidenceAwareDiscoveryAnalyzer,
)


class DiscoveryEngine:
    """
    Coordinate discovery, corpus evidence analysis, AI analysis,
    validation, and pending proposal storage.

    AI proposals are never automatically approved.
    The deterministic classifier is never modified by this layer.
    """

    def __init__(
        self,
        database_path: str,
        model: str = "llama3.2:latest",
    ) -> None:
        self.repository = ClassificationLearningRepository(database_path)
        self.evidence_analyzer = CandidateEvidenceAnalyzer(database_path)
        self.analyzer = EvidenceAwareDiscoveryAnalyzer(model=model)
        self.validator = DiscoveryProposalValidator()

    @staticmethod
    def _parse_examples(value) -> list[str]:
        import json

        if not value:
            return []

        try:
            parsed = json.loads(value)

            if isinstance(parsed, list):
                return [
                    item
                    for item in parsed
                    if isinstance(item, str) and item.strip()
                ]

            if isinstance(parsed, dict):
                examples = parsed.get("examples", [])

                if isinstance(examples, list):
                    return [
                        item
                        for item in examples
                        if isinstance(item, str) and item.strip()
                    ]

        except (TypeError, ValueError, json.JSONDecodeError):
            pass

        return [value] if isinstance(value, str) else []

    def get_candidates(self, minimum_seen: int = 3) -> list[dict]:
        rows = self.repository.get_pending(minimum_seen)

        candidates = []

        for row in rows:
            if row["knowledge_type"] != "discovery_candidate":
                continue

            if row["category"] != "UNKNOWN":
                continue

            term = row["term"].strip()

            if len(term.split()) < 2:
                continue

            candidates.append(self.build_candidate(row))

        return candidates

    def build_candidate(self, row) -> dict:
        return {
            "term": row["term"],
            "current_category": row["category"],
            "times_seen": row["times_seen"],
            "confidence": row["confidence"],
            "examples": self._parse_examples(
                row["example_listing"]
            ),
            "status": "NEEDS_ANALYSIS",
        }
    def _is_safe_for_auto_approval(
        self,
        candidate: dict,
        evidence: dict,
        analysis: dict,
        validation: dict,
    ) -> bool:
        """Return True only for exceptionally strong new-category discoveries."""

        if validation.get("decision") != "VALID":
            return False

        effective_discovery_type = str(
            validation.get("discovery_type")
            or analysis.get("discovery_type")
            or ""
        ).strip()

        if effective_discovery_type != "NEW_PRODUCT_CATEGORY":
            return False

        candidate_text = str(
            candidate.get("term") or ""
        ).strip().lower()

        proposed_category = str(
            analysis.get("proposed_category") or ""
        ).strip().lower()

        concept_description = str(
            analysis.get("concept_description") or ""
        ).strip().lower()

        candidate_words = {
            word
            for word in candidate_text.split()
            if len(word) >= 3
        }

        proposal_text = (
            f"{proposed_category} {concept_description}"
        )

        proposal_words = {
            word
            for word in proposal_text.split()
            if len(word) >= 3
        }

        if not candidate_words or not proposal_words:
            return False

        normalized_candidate_words = {
            word[:-1] if word.endswith("s") else word
            for word in candidate_words
        }

        normalized_proposal_words = {
            word[:-1] if word.endswith("s") else word
            for word in proposal_words
        }

        if not normalized_candidate_words.issubset(
                normalized_proposal_words
        ):
            return False

        evidence_pattern = self.validator.classify_evidence_pattern(evidence)

        if evidence_pattern.get("pattern") != "UNRECOGNIZED_CATEGORY_CANDIDATE":
            return False

        coherence = float(evidence.get("product_coherence") or 0.0)
        unknown_ratio = float(evidence.get("unknown_ratio") or 0.0)
        entropy = float(evidence.get("category_entropy") or 0.0)

        if coherence < 0.85:
            return False

        if unknown_ratio < 0.85:
            return False

        if entropy > 0.20:
            return False

        structured_evidence = self.validator._structured_evidence_check(
            analysis,
            evidence,
        )

        if structured_evidence.get("unsupported_claim_count", 0) > 0:
            return False

        if structured_evidence.get("missing_evidence_terms"):
            return False

        return True

    def discover(self, minimum_seen: int = 3) -> list[dict]:
        return self.get_candidates(minimum_seen)

    def analyze_and_store(
        self,
        candidate: dict,
    ) -> dict:
        """
        Analyze one discovery candidate using real corpus evidence,
        validate the AI proposal, and store the proposal.

        Exceptionally strong NEW_PRODUCT_CATEGORY discoveries may be
        automatically approved when they satisfy the strict safety criteria
        defined by _is_safe_for_auto_approval().
        """

        evidence = self.evidence_analyzer.analyze(candidate)

        analysis = self.analyzer.analyze(
            candidate,
            evidence,
        )

        validation = self.validator.validate(
            analysis,
            evidence,
        )
        evidence["evidence_pattern"] = self.validator.classify_evidence_pattern(
            evidence
        ).get("pattern")

        result = {
            "candidate": candidate,
            "evidence": evidence,
            "analysis": analysis,
            "validation": validation,
            "stored": False,
        }

        if validation["decision"] != "VALID":
            return result
        auto_approved = self._is_safe_for_auto_approval(
            candidate,
            evidence,
            analysis,
            validation,
        )

        proposed_category = str(
            analysis.get("proposed_category") or ""
        ).strip()

        confidence = float(
            analysis.get("confidence") or 0.0
        )

        reason = str(
            analysis.get("reason") or ""
        ).strip()

        if not proposed_category:
            return result

        self.repository.record_ai_proposal(
            candidate=candidate["term"],
            proposed_category=proposed_category,
            confidence=confidence,
            reason=reason,
            discovery_type=str(
                analysis.get("discovery_type") or ""
            ).strip(),
            concept_description=str(
                analysis.get("concept_description") or ""
            ).strip(),
            evidence_summary=str(
                analysis.get("evidence_summary") or ""
            ).strip(),
            evidence_terms=[
                str(item).strip()
                for item in (analysis.get("evidence_terms") or [])
                if str(item).strip()
            ],
            inferred_terms=[
                str(item).strip()
                for item in (analysis.get("inferred_terms") or [])
                if str(item).strip()
            ],
            unsupported_claims=[
                str(item).strip()
                for item in (analysis.get("unsupported_claims") or [])
                if str(item).strip()
            ],
            examples=[
                item.get("title")
                for item in evidence.get("titles", [])
                if isinstance(item, dict)
                and item.get("title")
            ],
        )
        if auto_approved:
            self.repository.approve_ai_proposal(
                candidate=candidate["term"],
                proposed_category=proposed_category,
            )

            self.repository.promote_ai_examples(
                candidate=candidate["term"],
                proposed_category=proposed_category,
            )

            result["auto_approved"] = True
        else:
            result["auto_approved"] = False

        result["stored"] = True

        return result

    def close(self) -> None:
        self.analyzer.close()
        self.evidence_analyzer.close()
        self.repository.close()
