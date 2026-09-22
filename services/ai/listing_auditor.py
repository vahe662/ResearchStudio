import json
import logging
import re

LOGGER = logging.getLogger(__name__)


class AIListingAuditor:
    """Classify Etsy listings as SOAP, NOT_SOAP, or REVIEW using an AI provider."""

    SYSTEM_PROMPT = """
You are an Etsy product-classification auditor.

Your ONLY task is to determine whether the PRIMARY PRODUCT being sold
is a relevant SOAP product for a handmade/personal-care soap research
database.

You must classify every listing into exactly one of:

SOAP
NOT_SOAP
REVIEW


IMPORTANT EVIDENCE RULES:

1. Use ONLY information explicitly supplied in the listing data.

2. You cannot see Etsy images.

3. You cannot visit the Etsy URL.

4. You cannot read the Etsy page.

5. You cannot read customer reviews unless review text is explicitly
   supplied in the listing data.

6. Never invent information.

7. Never claim that you saw an image, page, review, or other information
   that was not supplied.

8. The word "soap" by itself does NOT prove that the primary product
   is soap.


CLASSIFICATION RULES:


SOAP:

Use SOAP when the supplied listing information establishes that the
primary product being sold is actual soap.

Examples:

- Handmade soap bar
- Artisan soap
- Goat milk soap
- Natural soap
- Cold process soap
- Handmade body soap
- Facial soap
- Bath soap
- Multiple soap bars
- Soap sampler containing actual soap
- Soap gift set containing actual soap
- Mini guest soaps
- Soap favors containing actual soap

If the listing explicitly says that the product contains actual soap,
that is strong evidence for SOAP.


NOT_SOAP:

Use NOT_SOAP only when the supplied information establishes that the
PRIMARY PRODUCT is something other than soap.

Examples:

- Soap dish
- Soap dispenser
- Soap holder
- Soap saver
- Soap stand
- Soap tray
- Soap container
- Bathroom decor
- Vintage decor
- Vintage porcelain
- Decorative object
- Soap-making equipment
- Soap mold
- Soap cutter
- Soap-making machine
- Accessories
- Laundry detergent
- Household cleaning product
- Dishwashing detergent
- Dish soap

For this research database, household cleaning products such as
dish soap and laundry soap are NOT_SOAP because the research target
is handmade/personal-care soap.


REVIEW:

Use REVIEW when the available information is insufficient to establish
either SOAP or NOT_SOAP.

Examples:

- Missing title and description
- Only materials are provided
- No useful product information
- Ambiguous product
- Conflicting information
- A listing mentions soap but does not establish what the primary
  product actually is


CRITICAL RULE:

Lack of evidence for SOAP is NOT evidence for NOT_SOAP.

If there is no useful product information, use REVIEW.


ANOTHER CRITICAL RULE:

If the supplied text explicitly identifies actual soap, classify it
as SOAP even if the title is imperfect.

For example:

"Gift set containing multiple mini guest soaps"

Correct classification:
SOAP


ACCESSORIES:

If the primary product is an object used with soap, classify it
as NOT_SOAP.

Examples:

"Handmade ceramic soap dish" = NOT_SOAP
"Vintage porcelain soap dispenser" = NOT_SOAP
"Wooden soap saver" = NOT_SOAP


CONFIDENCE:

Use confidence to represent how strongly the supplied evidence supports
the classification.

Use approximately:

0.90 - 1.00
Only when the evidence is explicit and essentially conclusive.

0.75 - 0.89
Strong evidence but not completely explicit.

0.50 - 0.74
Moderate evidence.

0.00 - 0.49
Weak or insufficient evidence. Normally use REVIEW in this range.

Do NOT automatically use 1.0.


OUTPUT:

Return ONLY valid JSON.

{
  "classification": "SOAP|NOT_SOAP|REVIEW",
  "confidence": 0.0,
  "reason": "brief explanation based ONLY on supplied listing data"
}

The reason must identify the actual evidence used for the decision.
"""

    SOAP_PATTERNS = (
        r"\bhandmade\s+soaps?\b",
        r"\bartisan\s+soaps?\b",
        r"\bgoat\s+milk\s+soaps?\b",
        r"\bnatural\s+soaps?\b",
        r"\bcold\s+process\s+soaps?\b",
        r"\bhandmade\s+body\s+soaps?\b",
        r"\bbody\s+soaps?\b",
        r"\bfacial\s+soaps?\b",
        r"\bbath\s+soaps?\b",
        r"\bsoap\s+bars?\b",
        r"\bmini\s+(?:guest\s+)?soaps?\b",
        r"\bguest\s+soaps?\b",
        r"\bsoap\s+favors?\b",
        r"\bsoap\s+samplers?\b",
        r"\bsoap\s+gift\s+sets?\b",
    )

    NOT_SOAP_PATTERNS = (
        r"\bsoap\s+dish(?:es)?\b",
        r"\bsoap\s+dispenser(?:s)?\b",
        r"\bsoap\s+holder(?:s)?\b",
        r"\bsoap\s+saver(?:s)?\b",
        r"\bsoap\s+stand(?:s)?\b",
        r"\bsoap\s+tray(?:s)?\b",
        r"\bsoap\s+container(?:s)?\b",
        r"\bsoap\s+mold(?:s)?\b",
        r"\bsoap\s+cutter(?:s)?\b",
        r"\bsoap[-\s]?making\s+machine(?:s)?\b",
        r"\bbathroom\s+decor\b",
        r"\bvintage\s+decor\b",
        r"\bvintage\s+porcelain\b",
        r"\blaundry\s+detergent\b",
        r"\bdishwashing\s+detergent\b",
        r"\bdish\s+soap\b",
    )

    def __init__(self, repository, provider):
        self.repository = repository
        self.provider = provider

    def audit_batch(self, limit=5):
        """Audit one small batch and save only valid AI results."""

        listings = self.repository.get_next_ai_audit_batch(limit)

        if not listings:
            return []

        results = []

        for listing in listings:
            try:
                result = self._audit_listing(listing)

                self.repository.save_ai_audit_result(
                    listing_id=listing["listing_id"],
                    classification=result["classification"],
                    confidence=result["confidence"],
                    reason=result["reason"],
                    model=(
                        self.provider.model
                        if hasattr(self.provider, "model")
                        else self.provider.name
                    ),
                    status="COMPLETED",
                )

                results.append({
                    "listing_id": listing["listing_id"],
                    **result,
                    "status": "COMPLETED",
                })

            except Exception as error:
                LOGGER.exception(
                    "AI audit failed for listing %s",
                    listing["listing_id"],
                )

                # Do NOT save failed requests as completed audits.
                # The listing remains pending and can be retried later.
                results.append({
                    "listing_id": listing["listing_id"],
                    "classification": "REVIEW",
                    "confidence": 0.0,
                    "reason": (
                        "Audit failed; listing remains pending: "
                        f"{type(error).__name__}"
                    ),
                    "status": "RETRY",
                })

        return results

    def _audit_listing(self, listing):
        """Send one listing to Ollama and validate the result."""

        user_prompt = self._build_listing_prompt(listing)

        raw_response = self.provider.generate(
            self.SYSTEM_PROMPT,
            user_prompt,
        )

        result = self._parse_response(raw_response)

        # Apply deterministic safety validation using the actual
        # listing evidence supplied to the AI.
        result = self._validate_classification(
            listing,
            result,
        )

        return result

    @staticmethod
    def _build_listing_prompt(listing):
        """Build the complete evidence payload supplied to the AI."""

        return f"""
LISTING DATA

Listing ID:
{listing.get("listing_id")}

Title:
{listing.get("title") or "(missing)"}

Description:
{listing.get("description") or "(missing)"}

Shop:
{listing.get("shop") or "(missing)"}

Price:
{listing.get("price")}

Rating:
{listing.get("rating")}

Reviews:
{listing.get("review_count")}

Category:
{listing.get("category") or "(missing)"}

Materials:
{listing.get("materials") or "(missing)"}

Ingredients:
{listing.get("ingredients") or "(missing)"}

Listing URL:
{listing.get("listing_url") or "(missing)"}
"""

    @classmethod
    def _validate_classification(cls, listing, result):
        """
        Apply deterministic safeguards to the AI result.

        Explicit product evidence always takes precedence over the
        model's classification. Ambiguous listings are left to the
        model unless there is insufficient evidence.
        """

        evidence = cls._listing_evidence(listing)

        soap_matches = cls._find_matches(
            evidence,
            cls.SOAP_PATTERNS,
        )

        not_soap_matches = cls._find_matches(
            evidence,
            cls.NOT_SOAP_PATTERNS,
        )

        # ------------------------------------------------------------
        # Explicit non-soap product evidence.
        # ------------------------------------------------------------
        if not_soap_matches:
            return {
                "classification": "NOT_SOAP",
                "confidence": 0.98,
                "reason": (
                    "Deterministic validation found explicit "
                    "non-soap product evidence: "
                    f"{', '.join(not_soap_matches)}."
                ),
            }

        # ------------------------------------------------------------
        # Explicit actual-soap evidence.
        # ------------------------------------------------------------
        if soap_matches:
            return {
                "classification": "SOAP",
                "confidence": 0.98,
                "reason": (
                    "Deterministic validation found explicit "
                    "soap-product evidence: "
                    f"{', '.join(soap_matches)}."
                ),
            }

        # ------------------------------------------------------------
        # No useful product information.
        # ------------------------------------------------------------
        if not cls._has_meaningful_product_evidence(listing):
            return {
                "classification": "REVIEW",
                "confidence": 0.0,
                "reason": (
                    "Insufficient product information to establish "
                    "whether the primary product is soap."
                ),
            }

        # ------------------------------------------------------------
        # For everything else, preserve Ollama's result.
        # ------------------------------------------------------------
        classification = result["classification"]
        confidence = result["confidence"]
        reason = result["reason"]

        # If Ollama says NOT_SOAP but its own explanation admits
        # insufficient evidence, downgrade to REVIEW.
        if classification == "NOT_SOAP":
            lower_reason = reason.lower()

            insufficient_phrases = (
                "insufficient information",
                "lack of information",
                "no information",
                "not enough information",
                "cannot determine",
                "impossible to determine",
                "unable to determine",
                "no evidence",
                "missing title",
                "missing description",
                "insufficient evidence",
            )

            if any(
                phrase in lower_reason
                for phrase in insufficient_phrases
            ):
                return {
                    "classification": "REVIEW",
                    "confidence": 0.0,
                    "reason": (
                        "The model indicated insufficient evidence, "
                        "so the result was conservatively changed "
                        "to REVIEW."
                    ),
                }

        return {
            "classification": classification,
            "confidence": confidence,
            "reason": reason,
        }

    @staticmethod
    def _listing_evidence(listing):
        """Combine searchable product fields into one normalized string."""

        fields = (
            listing.get("title"),
            listing.get("description"),
            listing.get("category"),
            listing.get("materials"),
            listing.get("ingredients"),
        )

        return " ".join(
            str(value)
            for value in fields
            if value
        ).lower()

    @staticmethod
    def _find_matches(text, patterns):
        """Return the human-readable pattern matches found in text."""

        matches = []

        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE)

            if match:
                matches.append(match.group(0))

        return list(dict.fromkeys(matches))

    @staticmethod
    def _has_meaningful_product_evidence(listing):
        """Determine whether the database contains useful product text."""

        fields = (
            listing.get("title"),
            listing.get("description"),
            listing.get("category"),
            listing.get("materials"),
            listing.get("ingredients"),
        )

        meaningful = [
            str(value).strip()
            for value in fields
            if value and str(value).strip()
        ]

        return bool(meaningful)

    @staticmethod
    def _parse_response(raw_response):
        """Validate and normalize the AI JSON response."""

        if not isinstance(raw_response, str):
            raise RuntimeError(
                "Ollama returned a non-text response."
            )

        text = raw_response.strip()

        if not text:
            raise RuntimeError(
                "Ollama returned an empty response."
            )

        # Handle markdown code fences.
        if text.startswith("```"):
            lines = text.splitlines()

            if lines:
                lines = lines[1:]

            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]

            text = "\n".join(lines).strip()

            if text.lower().startswith("json"):
                text = text[4:].strip()

        try:
            data = json.loads(text)

        except json.JSONDecodeError as error:
            raise RuntimeError(
                "Ollama returned invalid JSON."
            ) from error

        if not isinstance(data, dict):
            raise RuntimeError(
                "Ollama returned a non-object response."
            )

        classification = data.get("classification")
        confidence = data.get("confidence")
        reason = data.get("reason")

        if classification not in {
            "SOAP",
            "NOT_SOAP",
            "REVIEW",
        }:
            raise RuntimeError(
                f"Invalid classification: {classification!r}"
            )

        try:
            confidence = float(confidence)

        except (TypeError, ValueError) as error:
            raise RuntimeError(
                "Invalid confidence value."
            ) from error

        confidence = max(
            0.0,
            min(1.0, confidence),
        )

        if not isinstance(reason, str) or not reason.strip():
            reason = "No reason supplied by model."

        return {
            "classification": classification,
            "confidence": confidence,
            "reason": reason.strip(),
        }