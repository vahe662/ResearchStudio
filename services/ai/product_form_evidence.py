import re
from collections import Counter, defaultdict


# Terms used only when a listing was classified as OTHER.
# Known product categories should come from product_classifier.py.
OTHER_PRODUCT_FORMS = {
    "bag": [
        "makeup bag",
        "cosmetic bag",
        "cosmetic pouch",
        "makeup pouch",
        "toiletry bag",
    ],
    "ring": [
        "ring",
    ],
    "bracelet": [
        "bracelet",
        "bangle",
    ],
    "earrings": [
        "earrings",
        "earring",
    ],
    "necklace": [
        "necklace",
        "choker",
    ],
    "pendant": [
        "pendant",
    ],
    "chain": [
        "chain",
    ],
    "cream": [
        "face cream",
        "skin cream",
        "body cream",
        "cream moisturizer",
    ],
}


def contains_term(text, term):
    pattern = (
        r"(?<![a-z0-9])"
        + re.escape(term.lower())
        + r"(?![a-z0-9])"
    )
    return re.search(pattern, text.lower()) is not None


def extract_other_product_forms(title):
    """
    Extract product-form evidence from a listing that was classified
    as OTHER by the deterministic classifier.

    This is evidence extraction, not classification.
    """
    matches = []

    for form, terms in OTHER_PRODUCT_FORMS.items():
        matched_terms = [
            term
            for term in terms
            if contains_term(title, term)
        ]

        if matched_terms:
            matches.append(
                {
                    "form": form,
                    "terms": matched_terms,
                }
            )

    return matches


def build_product_form_evidence(listings):
    """
    Build aggregate product-form evidence.

    listings must contain:
        title
        classification

    Optional:
        confidence
    """

    total = len(listings)

    classifier_distribution = Counter(
        item["classification"]
        for item in listings
    )

    form_counts = Counter()
    form_titles = defaultdict(list)

    listings_with_form_evidence = 0
    multi_form_listings = 0

    analyzed_listings = []

    for item in listings:
        title = item["title"]
        classification = item["classification"]

        forms = []

        # Existing classifier categories are authoritative.
        if classification != "OTHER":
            forms.append(
                {
                    "form": classification,
                    "terms": [],
                    "source": "classifier",
                }
            )

        # Only inspect vocabulary for OTHER listings.
        if classification == "OTHER":
            for match in extract_other_product_forms(title):
                forms.append(
                    {
                        "form": match["form"],
                        "terms": match["terms"],
                        "source": "other_title_evidence",
                    }
                )

        unique_forms = {}
        for form in forms:
            unique_forms.setdefault(
                form["form"],
                form,
            )

        forms = list(unique_forms.values())

        if forms:
            listings_with_form_evidence += 1

        if len(forms) > 1:
            multi_form_listings += 1

        for form in forms:
            name = form["form"]

            if form["source"] == "classifier":
                name = name.upper()

            form_counts[name] += 1
            form_titles[name].append(title)

        analyzed_listings.append(
            {
                "title": title,
                "classification": classification,
                "confidence": item.get("confidence", 0.0),
                "forms": forms,
            }
        )

    form_distribution = []

    for form, count in form_counts.most_common():
        ratio = count / total if total else 0.0

        form_distribution.append(
            {
                "form": form,
                "listing_count": count,
                "listing_ratio": ratio,
                "supporting_titles": form_titles[form],
            }
        )

    dominant_form = None
    dominant_ratio = 0.0
    secondary_ratio = 0.0

    if form_distribution:
        dominant_form = form_distribution[0]["form"]
        dominant_ratio = form_distribution[0]["listing_ratio"]

    if len(form_distribution) > 1:
        secondary_ratio = form_distribution[1]["listing_ratio"]

    return {
        "total_listings": total,
        "classifier_distribution": dict(
            classifier_distribution
        ),
        "product_forms": form_distribution,
        "form_diversity": len(form_distribution),
        "dominant_form": dominant_form,
        "dominant_form_ratio": dominant_ratio,
        "secondary_form_ratio": secondary_ratio,
        "listings_with_form_evidence": listings_with_form_evidence,
        "form_evidence_ratio": (
            listings_with_form_evidence / total
            if total
            else 0.0
        ),
        "multi_form_listings": multi_form_listings,
        "multi_form_listing_ratio": (
            multi_form_listings / total
            if total
            else 0.0
        ),
        "analyzed_listings": analyzed_listings,
    }
