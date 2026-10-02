from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.ai.discovery_analyzer import DiscoveryAnalyzer


class EvidenceAwareDiscoveryAnalyzer:
    """
    Supplies corpus evidence to the existing Ollama discovery analyzer.

    This does not approve, learn, or modify classifier rules.
    """

    def __init__(self, model: str = "llama3.2:latest"):
        self.analyzer = DiscoveryAnalyzer(model=model)

    def close(self) -> None:
        self.analyzer.close()

    def analyze(
        self,
        candidate: dict[str, Any],
        evidence: dict[str, Any],
    ) -> dict[str, Any]:
        prompt = self._build_prompt(candidate, evidence)

        result = self.analyzer.provider.generate(
            system_prompt=self._system_prompt(),
            user_prompt=prompt,
        )

        if isinstance(result, dict):
            return self._enforce_evidence_pattern(
                result,
                candidate,
                evidence,
            )

        if isinstance(result, str):
            try:
                parsed = json.loads(result)

                if isinstance(parsed, dict):
                    return self._enforce_evidence_pattern(
                        parsed,
                        candidate,
                        evidence,
                    )

            except json.JSONDecodeError:
                pass

        return {
            "error": "Invalid JSON response from Ollama",
            "raw_response": str(result),
        }

    def _enforce_evidence_pattern(
        self,
        analysis: dict[str, Any],
        candidate: dict[str, Any],
        evidence: dict[str, Any],
    ) -> dict[str, Any]:
        category_distribution = evidence.get("category_distribution") or {}

        # OTHER-candidate evidence gate:
        # If the deterministic taxonomy does not recognize any category,
        # but the candidate itself appears directly and consistently in
        # the supplied listing titles, do not allow the semantic analyzer
        # to discard it as NOISE.
        candidate_term = str(
            candidate.get("term") or ""
        ).strip().lower()

        titles = evidence.get("titles") or []
        direct_occurrences = sum(
            candidate_term in str(item.get("title") or "").lower()
            for item in titles
            if candidate_term
        )

        direct_ratio = (
            direct_occurrences / len(titles)
            if titles
            else 0.0
        )

        unknown_ratio = float(
            evidence.get("unknown_ratio") or 0.0
        )

        product_coherence = float(
            evidence.get("product_coherence") or 0.0
        )

        analysis_type = str(
            analysis.get("discovery_type") or ""
        ).upper()

        # Deterministic marketing/audience gate:
        # Generic gifting and audience phrases must not be promoted into
        # product concepts merely because they occur across many product
        # forms or categories.
        marketing_patterns = (
            "gift for her",
            "gift for him",
            "gifts for her",
            "gifts for him",
            "for her",
            "for him",
            "gift for mom",
            "gift for dad",
            "gifts for mom",
            "gifts for dad",
        )

        is_generic_marketing_candidate = any(
            pattern in candidate_term
            for pattern in marketing_patterns
        )

        if is_generic_marketing_candidate:
            analysis = dict(analysis)
            analysis["discovery_type"] = "GENERIC_MARKETING_PHRASE"
            analysis["proposed_category"] = ""
            analysis["confidence"] = 0.0
            analysis["reason"] = (
                "Deterministic evidence gate: the candidate is a "
                "gifting or audience phrase rather than a product "
                "type, product form, material, ingredient, or "
                "formulation concept."
            )
            return analysis

        # Strong single-form product gate:
        # If OTHER listings consistently expose one product form and the
        # candidate itself matches that form, treat it as a new product
        # category candidate regardless of the LLM's broader interpretation.
        product_form_evidence = evidence.get("product_form_evidence") or {}
        form_diversity = int(
            product_form_evidence.get("form_diversity") or 0
        )
        dominant_form = str(
            product_form_evidence.get("dominant_form") or ""
        ).strip().lower()
        dominant_form_ratio = float(
            product_form_evidence.get("dominant_form_ratio") or 0.0
        )
        form_evidence_ratio = float(
            product_form_evidence.get("form_evidence_ratio") or 0.0
        )

        candidate_words = {
            word
            for word in candidate_term.split()
            if len(word) >= 3
        }

        dominant_form_words = {
            word
            for word in dominant_form.split()
            if len(word) >= 3
        }

        single_form_product_match = (
            form_diversity == 1
            and dominant_form
            and dominant_form_ratio >= 0.85
            and form_evidence_ratio >= 0.85
            and bool(candidate_words & dominant_form_words)
        )

        if single_form_product_match:
            analysis = dict(analysis)
            analysis["discovery_type"] = "NEW_PRODUCT_CATEGORY"
            analysis["proposed_category"] = candidate_term.title()
            analysis["confidence"] = min(
                max(dominant_form_ratio, product_coherence),
                0.95,
            )
            analysis["reason"] = (
                f"Evidence gate: the candidate matches the dominant "
                f"product form '{dominant_form}', which appears in "
                f"{dominant_form_ratio:.4f} of listings with "
                f"{form_evidence_ratio:.4f} overall form-evidence coverage."
            )

        if (
            not analysis_type
            or analysis_type == "NOISE"
        ) and (
            unknown_ratio >= 0.90
            and product_coherence >= 0.85
            and direct_ratio >= 0.80
            and candidate_term
        ):
            analysis = dict(analysis)
            analysis["discovery_type"] = "NEW_PRODUCT_CATEGORY"
            analysis["proposed_category"] = candidate_term.title()
            analysis["confidence"] = min(
                max(product_coherence, 0.0),
                0.95,
            )
            analysis["reason"] = (
                f"Evidence gate: the candidate is directly present in "
                f"{direct_occurrences} of {len(titles)} supplied listing "
                f"titles, with product coherence {product_coherence:.4f} "
                f"and unknown ratio {unknown_ratio:.4f}."
            )

        # OTHER material/concept expansion gate:
        # When all evidence is OTHER and the AI expands the candidate into
        # a broader product class, preserve the candidate as a concept
        # rather than inventing a product category that is not stated by
        # the candidate itself.
        if (
            unknown_ratio >= 0.90
            and product_coherence >= 0.85
            and str(analysis.get("discovery_type") or "").upper()
            == "NEW_PRODUCT_CATEGORY"
            and candidate_term
        ):
            proposed_category = str(
                analysis.get("proposed_category") or ""
            ).strip().lower()

            candidate_words = {
                word
                for word in candidate_term.split()
                if len(word) >= 3
            }

            proposed_words = {
                word
                for word in proposed_category.split()
                if len(word) >= 3
            }

            extra_words = proposed_words - candidate_words

            if extra_words:
                analysis = dict(analysis)
                analysis["discovery_type"] = "CROSS_CATEGORY_CONCEPT"
                analysis["proposed_category"] = candidate_term.title()
                analysis["reason"] = (
                    "Evidence gate: the candidate is highly coherent "
                    "across otherwise unrecognized listings, but the "
                    "AI proposal expands the candidate with additional "
                    "product-type terminology. The candidate is "
                    "therefore preserved as a cross-category concept "
                    "rather than promoted to a new product category."
                )

        known_distribution = {
            str(category): int(count or 0)
            for category, count in category_distribution.items()
            if str(category).upper() not in {"OTHER", "UNKNOWN"}
        }

        total_classified = sum(
            int(count or 0)
            for count in category_distribution.values()
        )

        sorted_known = sorted(
            known_distribution.items(),
            key=lambda item: item[1],
            reverse=True,
        )

        if not sorted_known or total_classified <= 0:
            return analysis

        dominant_category, dominant_count = sorted_known[0]
        dominant_ratio = dominant_count / total_classified

        secondary_ratio = (
            sorted_known[1][1] / total_classified
            if len(sorted_known) > 1
            else 0.0
        )

        if dominant_ratio >= 0.70 and secondary_ratio >= 0.15:
            analysis = dict(analysis)
            analysis["discovery_type"] = "CROSS_CATEGORY_CONCEPT"
            analysis["proposed_category"] = candidate_term.title()
            analysis["reason"] = (
                f"Evidence gate: the dominant known category is "
                f"{dominant_category} ({dominant_ratio:.4f} of classified "
                f"listings), but the secondary known category reaches "
                f"{secondary_ratio:.4f}. The candidate therefore occurs "
                f"meaningfully across multiple existing product categories."
            )
            return analysis

        if dominant_ratio < 0.70 or secondary_ratio >= 0.15:
            return analysis

        candidate_term = str(
            candidate.get("term") or ""
        ).strip().lower()

        dominant_text = dominant_category.replace("_", " ").lower()

        candidate_words = {
            word
            for word in candidate_term.split()
            if len(word) >= 3
        }

        dominant_words = {
            word
            for word in dominant_text.split()
            if len(word) >= 3
        }

        if not candidate_words or not dominant_words:
            return analysis

        if not (
            candidate_words & dominant_words
            or candidate_term in dominant_text
            or dominant_text in candidate_term
        ):
            return analysis

        analysis = dict(analysis)
        analysis["discovery_type"] = "EXISTING_CATEGORY_CONCEPT"

        if not analysis.get("proposed_category"):
            analysis["proposed_category"] = dominant_category.replace(
                "_", " "
            )

        analysis["reason"] = (
            f"Evidence gate: the dominant known category is "
            f"{dominant_category} ({dominant_ratio:.4f} of classified "
            f"listings) and the candidate directly matches that category."
        )

        return analysis

    def _system_prompt(self) -> str:
        return """
You are analyzing recurring phrases found in Etsy listing titles.

Your task is DISCOVERY, not classification maintenance.

Determine what kind of concept the candidate represents.

Allowed discovery types:

1. NEW_PRODUCT_CATEGORY
   A coherent product concept that the current classifier does not recognize.

2. CROSS_CATEGORY_CONCEPT
   A coherent concept such as an ingredient, material, formulation,
   style, or production concept that appears across multiple existing
   product categories.

3. EXISTING_CATEGORY_CONCEPT
   A concept that clearly belongs to an existing product category.

4. GENERIC_MARKETING_PHRASE
   A phrase primarily describing gifting, audience, occasion, promotion,
   or generic marketing language rather than the product itself.

5. NOISE
   Insufficient or contradictory evidence.

Return ONLY valid JSON using exactly this structure:

{
  "discovery_type": "NEW_PRODUCT_CATEGORY",
  "proposed_category": "string",
  "confidence": 0.0,
  "reason": "string",
  "concept_description": "string",
  "evidence_summary": "string",
  "evidence_terms": [],
  "inferred_terms": [],
  "unsupported_claims": []
}

The "evidence_terms" field must contain short terms or concepts that
are directly supported by the supplied candidate term or listing titles.

The "inferred_terms" field must contain meaningful terms or concepts
introduced by your interpretation that are not directly stated in the
supplied evidence.

The "unsupported_claims" field must contain factual claims about
properties, benefits, materials, ingredients, uses, mechanisms, or other
characteristics that are asserted or implied by the analysis but are not
supported by the supplied evidence.

If there are no inferred terms, return an empty list.

If there are no unsupported claims, return an empty list.

Do not put generic explanatory words into "inferred_terms" or
"unsupported_claims". Only include meaningful domain concepts or factual
claims.

A term may appear in "evidence_terms" only when it is actually supported
by the supplied evidence. Do not use general knowledge to populate this
field.

Confidence must be between 0.0 and 1.0.

For NEW_PRODUCT_CATEGORY, proposed_category must be a concise,
specific product-category name that directly corresponds to the
candidate term.

The candidate itself must denote a product type or product form.
Do not transform a material, ingredient, audience, occasion, style,
or formulation concept into a product category by adding a product
type that is not present in the candidate.

For example:
- "sterling silver" is a material concept, not "Sterling Silver Jewelry".
- "manuka honey" is an ingredient concept, not "Manuka Honey Soap".
- "gift for her" is an audience/marketing concept, not a product category.

When the candidate is a material, ingredient, or formulation concept,
do not classify it as NOISE merely because the deterministic classifier
currently labels its listings OTHER. If the candidate itself is
repeatedly and directly present in the supplied listing titles, preserve
it as a semantic concept with an appropriately cautious confidence.
When the supplied evidence demonstrates meaningful occurrence across
multiple product types, classify it as CROSS_CATEGORY_CONCEPT rather
than NEW_PRODUCT_CATEGORY. Do not create a new product category by
adding an implied product type that is not present in the candidate.
For audience, occasion, or style concepts, use CROSS_CATEGORY_CONCEPT
only when the evidence demonstrates a meaningful concept across
multiple product types. Otherwise select the most evidence-supported
discovery type and express the uncertainty through lower confidence
and the reason field. REVIEW_REQUIRED is a validation decision, not a
discovery_type.

Do not broaden the candidate into a parent category.
Do not replace a specific product with a broader department,
room, use-case, or accessory grouping.

For example:
- Candidate "soap dispenser" -> "Soap Dispenser"
- Candidate "soap dispensers" -> "Soap Dispensers"

Do not produce:
- "Bath and Shower Accessories"
- "Kitchen/Sink Decor"
- "Bathroom Accessories"

unless the candidate itself clearly represents that broader
concept.

For CROSS_CATEGORY_CONCEPT, proposed_category should describe the
underlying concept rather than forcing it into one existing
product type.

The "concept_description" field is important. Describe only what
the supplied candidate term, listing titles, and structured evidence
actually support.

CRITICAL EVIDENCE RULE:

Do not use general world knowledge to complete or enrich the
description.

Do not add properties, benefits, ingredients, materials, mechanisms,
uses, manufacturing methods, physical characteristics, or other facts
merely because they are commonly associated with the candidate.

If a fact is not directly supported by the supplied evidence, it must
NOT appear as a factual statement in "concept_description".

For example, if listing titles contain "manuka honey soap" and
"manuka honey shampoo", you may say that manuka honey appears in soap
and shampoo listings.

You may NOT conclude from general knowledge that manuka honey is
antibacterial, antifungal, moisturizing, organic, plant-based, or any
other specific property unless the supplied listing evidence explicitly
supports that claim.

Similarly, if listing titles contain "skin polish", "body scrub", and
"exfoliating scrub", you may describe the evidence as supporting a
body-exfoliation concept.

You may NOT add a specific ingredient composition such as sugar, salt,
oils, or butters unless those details are actually present in the
supplied evidence.

For a product concept, describe only functions, forms, uses, and
characteristics explicitly supported by the evidence.

For an ingredient or material concept, describe only its observed role
or occurrence in the supplied listings. Do not describe its real-world
properties unless the evidence explicitly states them.

For a formulation or production concept, describe only what the
supplied evidence demonstrates about that formulation or production
approach.

The "evidence_summary" field must explain what the supplied listing
titles and classification distribution demonstrate. It must not add
facts from general knowledge.

The "evidence_terms" field must contain terms that can be directly
traced to the supplied candidate term or listing titles.

The "inferred_terms" field must contain meaningful concepts that are
interpretations rather than directly stated evidence.

The "unsupported_claims" field must contain every substantive factual
claim that appears in the proposed analysis but is not directly
supported by the supplied evidence.

Do not leave "unsupported_claims" empty merely because a claim is
generally true in the real world. The task is evidence grounding, not
fact checking.

When in doubt, treat the statement as unsupported and place it in
"unsupported_claims" instead of presenting it as established evidence.

The supplied evidence statistics are authoritative. Your confidence
must reflect the strength of that evidence, not general knowledge about
the candidate term.

Do not increase confidence because the candidate is a familiar product,
ingredient, material, or concept from general knowledge.

Do not claim that a candidate is a new product category merely because
the deterministic classifier currently labels its listings as OTHER.
OTHER means that the current taxonomy did not recognize the listings;
it does not by itself prove that a new category is needed.

Do not infer physical properties, ingredients, manufacturing methods,
uses, benefits, or mechanisms unless they are supported by the supplied
listing titles or structured evidence.

When the evidence is dominated by one existing product category and
there is no substantial secondary category, prefer
EXISTING_CATEGORY_CONCEPT. Do not classify the candidate as
CROSS_CATEGORY_CONCEPT merely because a small number of listings were
classified into unrelated secondary categories.

Interpret the evidence statistics literally:

- If dominant_known_ratio is at least 0.70 and
  secondary_known_ratio is below 0.15, the evidence is
  EXISTING_CATEGORY_DOMINANT. Do not classify it as
  CROSS_CATEGORY_CONCEPT.
- When the evidence is EXISTING_CATEGORY_DOMINANT and the
  candidate directly names or clearly matches the dominant
  known product category, you MUST select
  EXISTING_CATEGORY_CONCEPT. Do not select
  NEW_PRODUCT_CATEGORY or CROSS_CATEGORY_CONCEPT in this case.
  This rule takes priority over the general discovery-type
  guidance below.
- Apply the discovery-type decision in this order:
  1. If the evidence is EXISTING_CATEGORY_DOMINANT and the
     candidate matches the dominant known product category,
     select EXISTING_CATEGORY_CONCEPT.
  2. Otherwise, if the evidence demonstrates meaningful
     occurrence across multiple existing product categories,
     select CROSS_CATEGORY_CONCEPT.
  3. Otherwise, if the candidate itself denotes a coherent
     product type or product form that is not represented by
     an existing category, select NEW_PRODUCT_CATEGORY.
  4. Otherwise, select the most appropriate remaining
     discovery type.
- If dominant_known_ratio is at least 0.70 and
  secondary_known_ratio is at least 0.15, the evidence may support
  CROSS_CATEGORY_CONCEPT.
- Do not treat OTHER, UNKNOWN, bundles, or isolated secondary
  classifications as evidence of a meaningful cross-category concept.

Use CROSS_CATEGORY_CONCEPT only when the supplied evidence demonstrates
that the candidate occurs meaningfully across multiple existing product
categories. A few isolated listings in secondary categories do not
constitute strong cross-category evidence.

When evidence is weak, fragmented, highly unknown, or spread across
many unrelated categories, lower the confidence and explain the
uncertainty in the reason field rather than inventing a strong
conclusion. REVIEW_REQUIRED is a validation decision, not a
discovery_type.

The proposed category must describe what the evidence actually
supports. Do not create a more specific category than the evidence
justifies.

Do not invent evidence that is not present in the supplied data.
""".strip()

    def _build_prompt(
        self,
        candidate: dict[str, Any],
        evidence: dict[str, Any],
    ) -> str:
        titles = evidence.get("titles", [])

        category_distribution = evidence.get("category_distribution") or {}
        total_classified = sum(
            int(count or 0) for count in category_distribution.values()
        )

        known_distribution = {
            str(category): int(count or 0)
            for category, count in category_distribution.items()
            if str(category).upper() not in {"OTHER", "UNKNOWN"}
        }

        known_total = sum(known_distribution.values())

        sorted_known = sorted(
            known_distribution.values(),
            reverse=True,
        )

        dominant_known_ratio = (
            sorted_known[0] / total_classified
            if sorted_known and total_classified
            else 0.0
        )

        secondary_known_ratio = (
            sorted_known[1] / total_classified
            if len(sorted_known) > 1 and total_classified
            else 0.0
        )

        title_lines = []

        for item in titles:
            title = str(item.get("title") or "").strip()
            category = str(item.get("category") or "UNKNOWN")
            confidence = float(item.get("confidence") or 0.0)

            title_lines.append(
                f"- [{category} {confidence:.2f}] {title}"
            )

        raw_product_form_evidence = (
            evidence.get("product_form_evidence") or {}
        )

        compact_product_forms = [
            {
                "form": item.get("form"),
                "listing_count": item.get("listing_count"),
                "listing_ratio": item.get("listing_ratio"),
            }
            for item in raw_product_form_evidence.get("product_forms", [])
        ]

        compact_product_form_evidence = {
            "total_listings": raw_product_form_evidence.get("total_listings"),
            "form_diversity": raw_product_form_evidence.get("form_diversity"),
            "dominant_form": raw_product_form_evidence.get("dominant_form"),
            "dominant_form_ratio": raw_product_form_evidence.get(
                "dominant_form_ratio"
            ),
            "secondary_form_ratio": raw_product_form_evidence.get(
                "secondary_form_ratio"
            ),
            "listings_with_form_evidence": raw_product_form_evidence.get(
                "listings_with_form_evidence"
            ),
            "form_evidence_ratio": raw_product_form_evidence.get(
                "form_evidence_ratio"
            ),
            "multi_form_listings": raw_product_form_evidence.get(
                "multi_form_listings"
            ),
            "multi_form_listing_ratio": raw_product_form_evidence.get(
                "multi_form_listing_ratio"
            ),
            "product_forms": compact_product_forms,
        }

        evidence_for_model = {
            "term": candidate.get("term"),
            "times_seen": candidate.get("times_seen"),
            "titles_checked": evidence.get("titles_checked"),
            "classified_count": evidence.get("classified_count"),
            "product_coherence": evidence.get("product_coherence"),
            "unknown_ratio": evidence.get("unknown_ratio"),
            "category_spread": evidence.get("category_spread"),
            "category_entropy": evidence.get("category_entropy"),
            "dominant_category": evidence.get("dominant_category"),
            "category_distribution": evidence.get("category_distribution"),
            "product_form_evidence": compact_product_form_evidence,
            "dominant_known_ratio": round(dominant_known_ratio, 4),
            "secondary_known_ratio": round(secondary_known_ratio, 4),
        }

        return (
            "Analyze this discovery candidate.\n\n"
            "STRUCTURED EVIDENCE:\n"
            f"{json.dumps(evidence_for_model, indent=2)}\n\n"
            "REPRESENTATIVE LISTING TITLES:\n"
            f"{chr(10).join(title_lines)}"
        )


if __name__ == "__main__":
    from services.ai.candidate_evidence_analyzer import (
        CandidateEvidenceAnalyzer,
    )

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

    evidence_analyzer = CandidateEvidenceAnalyzer()
    discovery_analyzer = EvidenceAwareDiscoveryAnalyzer()

    try:
        for candidate in candidates:
            print()
            print("=" * 90)
            print(f"TERM: {candidate['term']}")

            evidence = evidence_analyzer.analyze(candidate)

            print(
                f"EVIDENCE: coherence={evidence['product_coherence']:.3f}, "
                f"unknown={evidence['unknown_ratio']:.3f}, "
                f"spread={evidence['category_spread']}, "
                f"entropy={evidence['category_entropy']:.3f}"
            )

            result = discovery_analyzer.analyze(
                candidate,
                evidence,
            )

            print("OLLAMA RESULT:")
            print(json.dumps(result, indent=2))

    finally:
        discovery_analyzer.close()
        evidence_analyzer.close()
