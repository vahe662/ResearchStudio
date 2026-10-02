"""
EtsyResearchStudio
services/ai/product_classifier.py

Generic, deterministic Etsy product classifier.

Architecture
------------
1. Normalize listing text.
2. Detect exclusions / review-like records.
3. Score product types using weighted evidence.
4. Detect bundles / multi-product listings.
5. Return an auditable classification.
6. Keep "what is this listing?" separate from
   "is this product relevant to my current research?"

The classifier does NOT depend on the current Etsy search target.

Examples:
    SOAP
    SHAMPOO
    LOTION
    BODY_BUTTER
    SUGAR_SCRUB
    SOAP_ACCESSORY
    DISH_SOAP
    OTHER
    REVIEW
    BUNDLE

Future product types can be added to PRODUCT_RULES without
changing the classification engine.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


# ============================================================================
# TYPES
# ============================================================================

@dataclass(frozen=True)
class Rule:
    """
    A weighted classification rule.

    weight:
        Positive score when the pattern matches.

    evidence:
        Human-readable evidence returned to the caller.

    exact:
        If True, the normalized title must contain the pattern as a
        standalone phrase.

    pattern:
        Regular expression.
    """

    pattern: str
    weight: float
    evidence: str
    exact: bool = False


@dataclass
class ClassificationResult:
    """
    Complete, auditable classification result.
    """

    product_type: str
    confidence: float
    evidence: List[str] = field(default_factory=list)
    scores: Dict[str, float] = field(default_factory=dict)
    alternatives: Dict[str, float] = field(default_factory=dict)
    is_bundle: bool = False
    bundle_types: List[str] = field(default_factory=list)
    normalized_title: str = ""

    def as_dict(self) -> dict:
        return {
            "product_type": self.product_type,
            "confidence": self.confidence,
            "evidence": list(self.evidence),
            "scores": dict(self.scores),
            "alternatives": dict(self.alternatives),
            "is_bundle": self.is_bundle,
            "bundle_types": list(self.bundle_types),
            "normalized_title": self.normalized_title,
        }


# ============================================================================
# PRODUCT TYPES
# ============================================================================

SOAP = "SOAP"
SHAMPOO = "SHAMPOO"
CONDITIONER = "CONDITIONER"
BODY_WASH = "BODY_WASH"
LOTION = "LOTION"
BALM = "BALM"
BODY_BUTTER = "BODY_BUTTER"
BODY_CREAM = "BODY_CREAM"
BODY_SCRUB = "BODY_SCRUB"
SUGAR_SCRUB = "SUGAR_SCRUB"
CANDLE = "CANDLE"
SOAP_ACCESSORY = "SOAP_ACCESSORY"
DISH_SOAP = "DISH_SOAP"
BUNDLE = "BUNDLE"
OTHER = "OTHER"
REVIEW = "REVIEW"


# ============================================================================
# TEXT NORMALIZATION
# ============================================================================

def normalize_text(value: object) -> str:
    """
    Normalize Etsy title/description text.

    Handles:
        - None
        - HTML entities
        - curly apostrophes
        - non-breaking spaces
        - repeated whitespace
        - case
    """

    if value is None:
        return ""

    text = str(value)

    # Decode HTML entities such as:
    # &#39;
    # &quot;
    # &amp;
    text = html.unescape(text)

    # Normalize common Unicode punctuation.
    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201b": "'",
        "\u2032": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u00a0": " ",
        "\u2009": " ",
        "\u202f": " ",
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    text = text.lower()

    # Treat separators as spaces.
    text = re.sub(r"[/|_,;:+]+", " ", text)

    # Keep apostrophes/hyphens because they can be meaningful.
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def normalize_for_matching(value: object) -> str:
    """
    Slightly more aggressive normalization used by regex matching.
    """

    text = normalize_text(value)

    # Convert isolated punctuation to spaces.
    text = re.sub(r"[()[\]{}!?*=<>~]+", " ", text)

    text = re.sub(r"\s+", " ", text)

    return text.strip()


# ============================================================================
# REVIEW / NON-LISTING DETECTION
# ============================================================================

REVIEW_RULES: Tuple[Rule, ...] = (
    Rule(
        r"\bsbar\b",
        45,
        "SBar record",
    ),
    Rule(
        r"\bb5g1\b",
        45,
        "B5G1 notation",
    ),
    Rule(
        r"\bwas\s+ad[kd]irondack\b",
        25,
        "historical product-name notation",
    ),
)


# ============================================================================
# INCIDENTAL / WEAK PHRASES
# ============================================================================

# These phrases should NEVER by themselves establish a product category.

WEAK_SOAP_PHRASES = {
    "the soap",
    "of soap",
    "and soap",
    "a soap",
    "this soap",
    "our soap",
    "your soap",
    "with soap",
    "the best soap",
    "whipped soap",
}

WEAK_GENERIC_PHRASES = {
    "soap",
    "soaps",
}

# Titles describing soap-making materials/equipment rather than
# finished soap products.
NON_PRODUCT_SUPPLY_PATTERNS: Tuple[str, ...] = (
    r"\bsoap\s+making\s+supplies\b",
    r"\bsoapmaking\s+supplies\b",
    r"\bsoap\s+making\s+kit\b",
    r"\bsoapmaking\s+kit\b",
    r"\bsoap\s+making\s+equipment\b",
    r"\bsoapmaking\s+equipment\b",
    r"\bsoap\s+making\s+materials\b",
    r"\bsoapmaking\s+materials\b",
    r"\bfor\s+resin\s+craft\b.*\bsoap\b",
)
# Titles that clearly describe containers, tools, digital products,
# ingredients, or other non-finished-product listings.
#
# These should not be classified as the finished product merely because
# the title contains words such as "soap", "lotion", or "candle".

NON_PRODUCT_LISTING_PATTERNS: Tuple[str, ...] = (

# Dispensers / pumps / containers
    r"\bshampoo\s+bar\s+holder\b",
    r"\bsoap\s+bottle\s+decor\b",
    r"\bsoap\s+dispenser(?:s)?\b",
    r"\bhandmade\s+soap\s+(?:pouch|bag|sack|sock)\b",
    r"\bsoap\s+bottle\s+holder(?:s)?\b",
    r"\bshampoo\s+comb\b",
    r"\bshampoo\s+brush\b",
    r"\bscalp\s+massager\b",
    r"\bhair\s+washing\s+tool\b",
    r"\blotion\s+dispenser(?:s)?\b",
    r"\bsoap\s+or\s+lotion\s+dispenser(?:s)?\b",
    r"\bliquid\s+soap\s+dispenser(?:s)?\b",
    r"\blotion\s+pump(?:s)?\b",
    r"\bsoap\s+pump(?:s)?\b",
    r"\bpump\s+bottle(?:s)?\b",
    r"\bdispenser\s+bottle(?:s)?\b",
    r"\bfoam\s+dispenser(?:s)?\b",
    r"\b(?:soap|lotion|foam)\s+dispenser(?:s)?\b",
    r"\bsoap\s+lotion\s+foam\s+dispenser(?:s)?\b",
    r"\bhand\s+soap\s+lotion\s+foam\s+dispenser(?:s)?\b",
    r"\bshampoo\s+refillable\s+bottle\b",
    r"\bshampoo\s+bottle\b",
    r"\bshampoo\s+refill\s+bottle\b",
    r"\brefillable\s+shampoo\s+bottle\b",
    r"\bconditioner\s+dispenser(?:s)?\b",
    r"\bshampoo\s+and\s+conditioner\s+dispenser(?:s)?\b",
    r"\bshampoo\s+conditioner\s+dispenser(?:s)?\b",
    r"\bshampoo\s+and\s+conditioner\s+dispenser\s+set\b",
    r"\bshampoo\s+conditioner\s+dispenser\s+set\b",
    r"\bempty\s+refillable\s+shower\s+bottles?\b",
# Lighter / unrelated accessory listings
    r"\blighter\s+cover\b",
    r"\blighter\s+case\b",
    r"\blighter\s+holder\b",
    r"\bcandle\s+accessor(?:y|ies)\b",
    r"\bcandle\s+topper\b",
    r"\bcandle\s+lid\b",
    r"\bcandle\s+cover\b",

#  Holders / stands / display pieces
    r"\bcandle\s+holder\b",
    r"\bcandle\s+holders\b",
    r"\bsoap\s+stand\b",
    r"\blotion\s+holder\b",
    r"\bdish\s+soap\s+dish\b",
    r"\bjewelry\s+dish\s+soap\s+dish\b",
    r"\bdisplay\s+riser\b",
    r"\bpedestal\s+stand\b",
    r"\bcandle\s+riser\b",
# Tools / molds / equipment
    r"\bcandle\s+making\s+tool\b",
    r"\bsoap\s+making\s+tool\b",
    r"\bcandle\s+snuffer\b",
    r"\bcandle\s+snuffers\b",
    r"\bcandle\s+wick\s+trimmer\b",
    r"\bcandle\s+wick\s+trimmers\b",
    r"\bcandle\s+making\s+.*\bempty\b",
    r"\bsoap\s+mold\b",
    r"\bsoap\s+molds\b",
    r"\bwax\s+melt\s+candle\s+making\b",
    r"\bsilicone\s+mold\b",

# Digital products / educational material
    r"\brecipe\s+pack\b",
    r"\brecipe\s+book\b",
    r"\brecipe\s+pdf\b",
    r"\bdigital\s+files?\b",
    r"\bprintable\b",
    r"\bplanner\s+pdf\b",
    r"\bproduction\s+planner\b",
    r"\bmaker\s+tracker\b",

# Ingredient / fragrance listings
    r"\bessential\s+oil\b.*\b(?:diffuser|aromatherapy|fragrance)\b",
    r"\bfragrance\s+oil\b.*\b(?:soap|candle)\s+making\b",
    r"\bsoap\s+candle\s+making\b",
    r"\bcandle\s+soap\s+making\b",
)


# ============================================================================
# HIGH-VALUE PRODUCT RULES
# ============================================================================
#
# The classification engine is generic.
#
# These rules are data.
#
# Adding another product category means adding rules here rather than
# rewriting the classification algorithm.
# ============================================================================


PRODUCT_RULES: Dict[str, Tuple[Rule, ...]] = {

    # ------------------------------------------------------------------------
    # SOAP
    # ------------------------------------------------------------------------

    SOAP: (
        # Very strong explicit product phrases.
        Rule(r"\bvegan\s+soap\b", 30, "vegan soap"),
        Rule(r"\bscented\s+soap\b", 25, "scented soap"),
        Rule(r"\bhandmade\s+soap\b", 30, "handmade soap"),
        Rule(r"\bhandcrafted\s+soap\b", 30, "handcrafted soap"),
        Rule(r"\bcold\s+process\s+soap\b", 35, "cold process soap"),
        Rule(r"\bcold\s+processed\s+soap\b", 35, "cold processed soap"),
        Rule(r"\bcoldprocessed\s+soap\b", 35, "coldprocessed soap"),
        Rule(
             r"\bfacial\s+bar\b",
             35,
             "facial bar",
        ),

        Rule(r"\bsoap\s+bar\b", 28, "soap bar"),
        Rule(r"\bbar\s+soap\b", 28, "bar soap"),
        Rule(r"\bbath\s+and\s+shower\s+bar\b", 28, "bath and shower bar"),
        Rule(r"\bbath\s+shower\s+bar\b", 28, "bath shower bar"),
        Rule(r"\bbath\s+bar\b", 24, "bath bar"),
        Rule(r"\bshower\s+bar\b", 24, "shower bar"),
        Rule(r"\bsoap\s+bars\b", 28, "soap bars"),
        Rule(r"\bbar\s+soaps\b", 28, "bar soaps"),

        Rule(r"\bartisan\s+soap\b", 27, "artisan soap"),
        Rule(r"\bartisan\s+soaps\b", 27, "artisan soaps"),
        Rule(r"\bnatural\s+soap\b", 24, "natural soap"),
        Rule(r"\bnatural\s+soaps\b", 24, "natural soaps"),
        Rule(r"\borganic\s+soap\b", 24, "organic soap"),
        Rule(r"\borganic\s+soaps\b", 24, "organic soaps"),
        Rule(r"\bvegan\s+soaps\b", 25, "vegan soaps"),

        # Milk soaps.
        Rule(r"\bgoat\s+milk\s+soap\b", 32, "goat milk soap"),
        Rule(r"\bgoats\s+milk\s+soap\b", 32, "goats milk soap"),
        Rule(r"\bgoat's\s+milk\s+soap\b", 32, "goat's milk soap"),
        Rule(r"\bmilk\s+soap\b", 25, "milk soap"),
        Rule(r"\bsheep\s+milk\s+soap\b", 30, "sheep milk soap"),
        Rule(r"\bdonkey\s+milk\s+soap\b", 30, "donkey milk soap"),

        # Animal-fat soaps.
        Rule(r"\btallow\s+soap\b", 30, "tallow soap"),
        Rule(r"\blard\s+soap\b", 30, "lard soap"),
        Rule(r"\bbison\s+tallow\s+soap\b", 32, "bison tallow soap"),

        # Specialty soaps.
        Rule(r"\baleppo\s+soap\b", 32, "Aleppo soap"),
        Rule(r"\bturkish\s+soap\b", 27, "Turkish soap"),
        Rule(r"\bmarseille\s+soap\b", 32, "Marseille soap"),
        Rule(r"\bfrench\s+soap\b", 24, "French soap"),
        Rule(r"\bblack\s+soap\b", 25, "black soap"),
        Rule(r"\bglycerin\s+soap\b", 30, "glycerin soap"),
        Rule(r"\bglycerine\s+soap\b", 30, "glycerine soap"),
        Rule(r"\bcastile\s+soap\b", 32, "Castile soap"),
        Rule(r"\bhoney\s+soap\b", 25, "honey soap"),
        Rule(r"\bcoffee\s+soap\b", 25, "coffee soap"),
        Rule(r"\bturmeric\s+soap\b", 25, "turmeric soap"),
        Rule(r"\bkojic\s+(?:acid\s+)?soap\b", 28, "kojic soap"),
        Rule(r"\bsalt\s+soap\b", 25, "salt soap"),
        Rule(r"\bshave\s+soap\b", 28, "shave soap"),
        Rule(r"\bjelly\s+soap\b", 28, "jelly soap"),
        Rule(r"\bfelted\s+soap\b", 28, "felted soap"),
        Rule(r"\bseashell\s+soap\b", 27, "seashell soap"),
        Rule(r"\bflower\s+soap\b", 27, "flower soap"),
        Rule(r"\bsoap\s+flower\b", 27, "soap flower"),
        Rule(r"\bsoap\s+flowers\b", 27, "soap flowers"),
        Rule(r"\bdecorative\s+soap\b", 25, "decorative soap"),
        Rule(r"\bdessert\s+soap\b", 27, "dessert soap"),
        Rule(r"\britual\s+soap\b", 27, "ritual soap"),
        Rule(r"\bspiritual\s+soap\b", 27, "spiritual soap"),

        # Bulk / sample / end pieces.
        Rule(r"\bsoap\s+ends?\b", 27, "soap ends"),
        Rule(r"\bsoap\s+scraps?\b", 27, "soap scraps"),
        Rule(r"\bsoap\s+pieces?\b", 25, "soap pieces"),
        Rule(r"\bsoap\s+samples?\b", 27, "soap samples"),
        Rule(r"\bsoap\s+sampler\b", 35, "soap sampler"),
        Rule(r"\bsoap\s+sampler\s+set\b", 38, "soap sampler set"),
        Rule(r"\bsoap\s+gift\s+set\b", 25, "soap gift set"),
        Rule(r"\bsoap\s+set\b", 25, "soap set"),
        Rule(r"\bsoap\s+bundle\b", 25, "soap bundle"),
        Rule(r"\bbulk\s+soap\b", 27, "bulk soap"),
        Rule(r"\bwholesale\s+soap\b", 27, "wholesale soap"),
        Rule(r"\bsoap\s+loaves?\b", 30, "soap loaves"),

        # Common constructions where "soap" occurs at the end.
        #
        # This is intentionally generic enough to catch:
        #   Kraken Awakes Soap
        #   Yuzu Soap
        #   Dice Soap
        #   Potato Soap
        #   Cactus Blossom Soap
        #
        # But it does NOT give full confidence by itself.
        Rule(
            r"\b(?!with\s+soap\b)[a-z0-9&'\-]+\s+soap\b",
            12,
            "product-name soap construction",
        ),

        Rule(
            r"\b[a-z0-9&'\-]+\s+soaps\b",
            12,
            "product-name soaps construction",
        ),

        # Stronger two-word constructions.
        Rule(
            r"\b(?!with\s+soap\b)[a-z0-9&'\-]+\s+[a-z0-9&'\-]+\s+soap\b",
            16,
            "named soap construction",
        ),

        # Soap used as a noun with common product context.
        Rule(r"\bbody\s+soap\b", 24, "body soap"),
        Rule(r"\bbath\s+soap\b", 24, "bath soap"),
        Rule(r"\bface\s+soap\b", 24, "face soap"),
        Rule(r"\bshower\s+soap\b", 24, "shower soap"),
        Rule(r"\bhand\s+soap\b", 24, "hand soap"),
        Rule(r"\bguest\s+soap\b", 27, "guest soap"),
        Rule(r"\bmini\s+soap\b", 27, "mini soap"),
        Rule(r"\bpocket\s+soap\b", 27, "pocket soap"),
        Rule(r"\btravel\s+soap\b", 27, "travel soap"),
        Rule(r"\bpersonalized\s+soap\b", 27, "personalized soap"),
        Rule(r"\bsoap\s+favor\b", 27, "soap favor"),
        Rule(r"\bsoap\s+favors\b", 27, "soap favors"),
    ),

    # ------------------------------------------------------------------------
    # SHAMPOO
    # ------------------------------------------------------------------------

SHAMPOO: (
    Rule(r"\bshampoo\b", 28, "shampoo"),
    Rule(r"\bshampoo\s+bar\b", 40, "shampoo bar"),
    Rule(r"\bshampoo\s+bars\b", 40, "shampoo bars"),
    Rule(r"\bsolid\s+shampoo\b", 38, "solid shampoo"),
    Rule(r"\bsolid\s+shampoo\s+bar\b", 42, "solid shampoo bar"),
    Rule(r"\bshampoo\s+soap\b", 30, "shampoo soap"),
    Rule(r"\bhair\s+cleanse\b", 28, "hair cleanse"),
    Rule(r"\bhair\s+cleanses\b", 28, "hair cleanses"),
    Rule(r"\bhair\s+cleanser\b", 28, "hair cleanser"),
    Rule(r"\bhair\s+cleansers\b", 28, "hair cleansers"),
    Rule(r"\bscalp\s+cleanse\b", 28, "scalp cleanse"),
    Rule(r"\bscalp\s+cleanser\b", 28, "scalp cleanser"),
    Rule(r"\bscalp\s+cleansers\b", 28, "scalp cleansers"),
),
    # ------------------------------------------------------------------------
    # CONDITIONER
    # ------------------------------------------------------------------------

    CONDITIONER: (
        Rule(r"\bconditioner\b", 28, "conditioner"),
        Rule(r"\bconditioner\s+bar\b", 40, "conditioner bar"),
        Rule(r"\bconditioner\s+bars\b", 40, "conditioner bars"),
        Rule(r"\bsolid\s+conditioner\b", 38, "solid conditioner"),
        Rule(r"\bsolid\s+conditioner\s+bar\b", 42, "solid conditioner bar"),
    ),
    # ------------------------------------------------------------------------
    # BODY WASH
    # ------------------------------------------------------------------------

    BODY_WASH: (
        Rule(r"\bbody\s+wash\b", 35, "body wash"),
        Rule(r"\bbody\s+washes\b", 35, "body washes"),
        Rule(r"\bbody\s+wash\s+bar\b", 42, "body wash bar"),
        Rule(r"\bbody\s+wash\s+bars\b", 42, "body wash bars"),
        Rule(r"\bshower\s+gel\b", 35, "shower gel"),
        Rule(r"\bshower\s+gels\b", 35, "shower gels"),
    ),

    # ------------------------------------------------------------------------
    # LOTION
    # ------------------------------------------------------------------------

    LOTION: (
        Rule(r"\blotion\b", 35, "lotion"),
        Rule(r"\bbody\s+lotion\b", 42, "body lotion"),
        Rule(r"\bhand\s+lotion\b", 40, "hand lotion"),
        Rule(r"\bface\s+lotion\b", 40, "face lotion"),
        Rule(r"\bhand\s+cream\b", 40, "hand cream"),
        Rule(r"\bhand\s+creme\b", 40, "hand creme"),
        Rule(r"\bmoisturizing\s+lotion\b", 38, "moisturizing lotion"),
    ),
# ------------------------------------------------------------------------
# BALM
# ------------------------------------------------------------------------

BALM: (
    Rule(r"\bbalm\b", 35, "balm"),
    Rule(r"\bbody\s+balm\b", 40, "body balm"),
    Rule(r"\bface\s+balm\b", 40, "face balm"),
    Rule(r"\bfacial\s+balm\b", 40, "facial balm"),
    Rule(r"\bhand\s+balm\b", 40, "hand balm"),
    Rule(r"\bfoot\s+balm\b", 40, "foot balm"),
    Rule(r"\bhair\s+balm\b", 40, "hair balm"),
    Rule(r"\btallow\s+balm\b", 40, "tallow balm"),
    Rule(r"\bhealing\s+balm\b", 40, "healing balm"),
    Rule(r"\bmoisturizing\s+balm\b", 40, "moisturizing balm"),
    Rule(r"\bsolid\s+balm\b", 40, "solid balm"),
),

    # ------------------------------------------------------------------------
    # BODY BUTTER
    # ------------------------------------------------------------------------

BODY_BUTTER: (
    Rule(r"\bbody\s+butter\b", 45, "body butter"),
    Rule(r"\bwhipped\s+body\s+butter\b", 48, "whipped body butter"),
    Rule(r"\bbody\s+butters\b", 45, "body butters"),
    Rule(
      r"(?=.*\bshea\s+butter\b)(?=.*\bskin\s+food\b)(?=.*\bbody\b)",
      45,
      "body shea butter skin food",
 ),
),
    # ------------------------------------------------------------------------
    # BODY CREAM
    # ------------------------------------------------------------------------

    BODY_CREAM: (
        Rule(r"\bbody\s+cream\b", 45, "body cream"),
        Rule(r"\bbody\s+creme\b", 45, "body creme"),
        Rule(r"\bwhipped\s+body\s+cream\b", 48, "whipped body cream"),
        Rule(r"\bbody\s+creams\b", 45, "body creams"),
    ),

    # ------------------------------------------------------------------------
    # BODY SCRUB
    # ------------------------------------------------------------------------

BODY_SCRUB: (
    Rule(r"\bbody\s+scrub\b", 45, "body scrub"),
    Rule(r"\bbody\s+scrubs\b", 45, "body scrubs"),
    Rule(r"\bexfoliating\s+body\s+scrub\b", 48, "exfoliating body scrub"),
    Rule(r"\bsalt\s+scrub\b", 45, "salt scrub"),
    Rule(r"\bsalt\s+scrubs\b", 45, "salt scrubs"),
    Rule(r"\bbody\s+polish\b", 45, "body polish"),
    Rule(r"\bbody\s+polishes\b", 45, "body polishes"),
),

    # ------------------------------------------------------------------------
    # SUGAR SCRUB
    # ------------------------------------------------------------------------

    SUGAR_SCRUB: (
        Rule(r"\bsugar\s+scrub\b", 45, "sugar scrub"),
        Rule(r"\bsugar\s+scrubs\b", 45, "sugar scrubs"),
        Rule(r"\bbody\s+sugar\s+scrub\b", 48, "body sugar scrub"),
    ),

    # ------------------------------------------------------------------------
    # CANDLE
    # ------------------------------------------------------------------------

    CANDLE: (
        Rule(r"\bbeeswax\s+candle\b", 45, "beeswax candle"),
        Rule(r"\bhandmade\s+candle\b", 45, "handmade candle"),
        Rule(r"\bhandcrafted\s+candle\b", 45, "handcrafted candle"),
        Rule(r"\bsoy\s+candle\b", 40, "soy candle"),
        Rule(r"\bcoconut\s+wax\s+candle\b", 42, "coconut wax candle"),
        Rule(r"\bpillar\s+candle\b", 45, "pillar candle"),
        Rule(r"\bjar\s+candle\b", 40, "jar candle"),
        Rule(r"\bscented\s+candle\b", 38, "scented candle"),
        Rule(r"\bcandle\b", 35, "candle"),
        Rule(r"\bcandles\b", 35, "candles"),
    ),

    # ------------------------------------------------------------------------
    # SOAP ACCESSORIES
    # ------------------------------------------------------------------------

SOAP_ACCESSORY: (
    Rule(r"\bsoap\s+mold\b", 45, "soap mold"),
    Rule(r"\bsoap\s+molds\b", 45, "soap molds"),
    Rule(r"\bsoap\s+saver\b", 45, "soap saver"),
    Rule(r"\bsoap\s+savers\b", 45, "soap savers"),
    Rule(r"\bsoap\s+holder\b", 45, "soap holder"),
    Rule(r"\bsoap\s+holders\b", 45, "soap holders"),
    Rule(r"\bsoap\s+saver\s+bag\b", 52, "soap saver bag"),
    Rule(r"\bsoap\s+saver\s+sack\b", 52, "soap saver sack"),
    Rule(r"\bsoap\s+saver\s+net\b", 50, "soap saver net"),
    Rule(r"\bsoap\s+saver\s+sock\b", 50, "soap saver sock"),
    Rule(r"\bsoap\s+saver\s+pouch\b", 52, "soap saver pouch"),
    Rule(r"\bsisal\s+soap\s+saver\b", 55, "sisal soap saver"),
    Rule(r"\bsoap\s+bag\b", 38, "soap bag"),

    Rule(r"\bsoap\s+dish\b", 45, "soap dish"),
    Rule(r"\bsoap\s+tin\b", 45, "soap tin"),
    Rule(r"\bsoap\s+case\b", 45, "soap case"),
    Rule(r"\bsoap\s+box\b", 40, "soap box"),
    Rule(r"\bsoap\s+tray\b", 45, "soap tray"),
    Rule(r"\bsoap\s+drain\b", 35, "soap drain"),
    Rule(r"\bsoap\s+dish\s+with\s+drain\b", 55, "soap dish with drain"),
),
    # ------------------------------------------------------------------------
    # DISH SOAP
    # ------------------------------------------------------------------------

    DISH_SOAP: (
        Rule(r"\bdishwashing\s+soap\b", 60, "dishwashing soap"),
        Rule(r"\bdish\s+washing\s+soap\b", 60, "dish washing soap"),
        Rule(r"\bsolid\s+dish\s+soap\b", 75, "solid dish soap"),
        Rule(r"\bkitchen\s+dish\s+soap\b", 65, "kitchen dish soap"),
        Rule(r"\bdish\s+soap\b", 45, "dish soap"),
    ),
}


# ============================================================================
# BUNDLE DETECTION
# ============================================================================

# These indicate that the title is explicitly presenting multiple products.

BUNDLE_TERMS: Tuple[Rule, ...] = (
    Rule(r"\bgift\s+box\b", 1, "gift box"),
    Rule(r"\bgift\s+set\b", 1, "gift set"),
    Rule(r"\bspa\s+gift\s+box\b", 1, "spa gift box"),
    Rule(r"\bbundle\b", 1, "bundle"),
    Rule(r"\bset\b", 1, "set"),
    Rule(r"\bcollection\b", 1, "collection"),
    Rule(r"\bkit\b", 1, "kit"),
    Rule(r"\bwith\s+soap\b", 1, "with soap"),
    Rule(r"\bwith\s+lotion\b", 1, "with lotion"),
    Rule(r"\bwith\s+scrub\b", 1, "with scrub"),
    Rule(r"\bwith\s+body\s+butter\b", 1, "with body butter"),
)


# ============================================================================
# PRODUCT PRIORITY
# ============================================================================
#
# Used when two categories have strong evidence.
#
# This is NOT a universal truth hierarchy. It simply prevents generic
# "soap" evidence from beating a highly specific category.
# ============================================================================

PRODUCT_PRIORITY: Tuple[str, ...] = (
    DISH_SOAP,
    SOAP_ACCESSORY,
    SHAMPOO,
    CONDITIONER,
    CANDLE,
    BODY_BUTTER,
    BODY_CREAM,
    BODY_SCRUB,
    SUGAR_SCRUB,
    LOTION,
    BALM,
    SOAP,
)

# Product types that frequently describe the SAME physical product.
#
# These relationships must NOT automatically create a BUNDLE.
# For example:
#
#   "Body Cream / Lotion"          -> one product
#   "Whipped Body Butter / Lotion" -> one product
#   "Sugar Scrub / Body Scrub"     -> one product
#
# This is deliberately data-driven so future product types can be
# added without rewriting the bundle engine.
SAME_PRODUCT_COMBINATIONS = {
    frozenset((SOAP, SHAMPOO)),
    frozenset((SOAP, SUGAR_SCRUB)),
    frozenset((SOAP, DISH_SOAP)),
    frozenset((SOAP, BODY_WASH)),
    frozenset((SHAMPOO, BODY_WASH)),
}
SAME_PRODUCT_RELATIONSHIPS = {
    LOTION: {BODY_CREAM, BODY_BUTTER, BALM},
    BALM: {LOTION, BODY_CREAM, BODY_BUTTER},
    BODY_CREAM: {LOTION, BODY_BUTTER, BALM},
    BODY_BUTTER: {LOTION, BODY_CREAM, BALM},
    BODY_SCRUB: {SUGAR_SCRUB},
    SUGAR_SCRUB: {BODY_SCRUB},
}

# ============================================================================
# HELPERS
# ============================================================================

def _pattern_matches(pattern: str, text: str) -> bool:
    try:
        return re.search(pattern, text, flags=re.IGNORECASE) is not None
    except re.error:
        return False


def _collect_matches(
    product_type: str,
    text: str,
) -> Tuple[float, List[str]]:
    """
    Score one product category.
    """

    score = 0.0
    evidence: List[str] = []

    for rule in PRODUCT_RULES.get(product_type, ()):
        if _pattern_matches(rule.pattern, text):
            score += rule.weight

            if rule.evidence not in evidence:
                evidence.append(rule.evidence)

    return score, evidence


def _has_strong_soap_evidence(text: str) -> bool:
    """
    Determine whether the title contains evidence strong enough that
    generic "soap" evidence should not matter.
    """

    strong_patterns = (
        r"\bvegan\s+soap\b",
        r"\bscented\s+soap\b",
        r"\bhandmade\s+soap\b",
        r"\bhandcrafted\s+soap\b",
        r"\bcold\s+process\s+soap\b",
        r"\bcold\s+processed\s+soap\b",
        r"\bsoap\s+bar\b",
        r"\bbar\s+soap\b",
        r"\bartisan\s+soap\b",
        r"\bgoat\s+milk\s+soap\b",
        r"\bgoats\s+milk\s+soap\b",
        r"\bgoat's\s+milk\s+soap\b",
        r"\btallow\s+soap\b",
        r"\blard\s+soap\b",
        r"\bglycerin\s+soap\b",
        r"\baleppo\s+soap\b",
        r"\bcastile\s+soap\b",
        r"\bsoap\s+ends?\b",
        r"\bsoap\s+sampler\b",
        r"\bsoap\s+loaves?\b",
        r"\bsoap\s+favors?\b",
        r"\bmini\s+soap\b",
        r"\bguest\s+soap\b",
        r"\bsingle\s+use\s+soap\b",
        r"\bsoap\s+chips?\b",
    )

    if _pattern_matches(r"\bhandmade\s+soap\s+(?:pouch|bag|sack|sock)\b", text):
        return any(
            _pattern_matches(pattern, text)
            for pattern in strong_patterns
            if pattern != r"\bhandmade\s+soap\b"
        )

    return any(_pattern_matches(pattern, text) for pattern in strong_patterns)


def _remove_weak_soap_evidence(
    evidence: List[str],
    text: str,
) -> List[str]:
    """
    Remove generic soap evidence when stronger evidence exists.
    """

    # "with soap", "and soap", and "& soap" commonly describe
    # soap as an included item rather than the listing itself.
    # Remove generic construction evidence in those cases, while
    # preserving strong evidence such as "handmade soap".
    if _pattern_matches(r"\b(?:with|and)\s+soap\b", text) or _pattern_matches(
        r"&\s+soap\b", text
    ):
        evidence = [
            item
            for item in evidence
            if item not in {
                "product-name soap construction",
                "product-name soaps construction",
                "named soap construction",
            }
        ]

    if not _has_strong_soap_evidence(text):
        return evidence

    weak = {
        "product-name soap construction",
        "product-name soaps construction",
        "named soap construction",
        "generic soap phrase",
        "generic soaps phrase",
        "soap",
        "soaps",
    }

    return [item for item in evidence if item not in weak]


def _detect_review(text: str) -> Tuple[float, List[str]]:
    score = 0.0
    evidence: List[str] = []

    for rule in REVIEW_RULES:
        if _pattern_matches(rule.pattern, text):
            score += rule.weight
            if rule.evidence not in evidence:
                evidence.append(rule.evidence)

    return score, evidence


def _detect_bundle(
    text: str,
    scores: Dict[str, float],
) -> Tuple[bool, List[str]]:
    """
    Detect a genuine multi-product listing.

    We only classify as BUNDLE when multiple product categories have
    meaningful evidence. A title such as "soap gift set" is still SOAP
    unless another independent product category is present.

    Some categories are different descriptions of the same physical
    product and must not automatically create a bundle.
    """

    meaningful = [
        product_type
        for product_type, score in scores.items()
        if score >= 20
        and product_type not in {OTHER, REVIEW, BUNDLE}
    ]

    # Some product types are frequently different names for the
    # same physical product. Keep only the strongest representative
    # of related types for normal listings.
    #
    # An explicit gift box means the named products are being
    # presented as separate components, so preserve all categories.
    has_explicit_gift_box = _pattern_matches(
        r"\bgift\s+box\b",
        text,
    )

    if has_explicit_gift_box:
        filtered_meaningful = list(meaningful)
    else:
        filtered_meaningful = []

        for product_type in meaningful:
            related_types = SAME_PRODUCT_RELATIONSHIPS.get(
                product_type,
                set(),
            )

            is_weaker_variant = any(
                other_type in meaningful
                and (
                    scores.get(other_type, 0) > scores.get(product_type, 0)
                    or (
                        scores.get(other_type, 0)
                        == scores.get(product_type, 0)
                        and PRODUCT_PRIORITY.index(other_type)
                        < PRODUCT_PRIORITY.index(product_type)
                    )
                )
                for other_type in related_types
            )

            if not is_weaker_variant:
                filtered_meaningful.append(product_type)


    meaningful = filtered_meaningful

    # Remove accessory-only evidence from multi-product determination.
    # A soap + soap dish is usually still a soap listing rather than a
    # fundamentally different product bundle.
    meaningful_core = [
        product_type
        for product_type in meaningful
        if product_type != SOAP_ACCESSORY
    ]

    # Some category combinations describe one physical product rather
    # than a true multi-product bundle.
    # Some category combinations describe one physical product rather
    # than a true multi-product bundle.
    #
    # An explicit gift box indicates that the categories are being
    # presented as separate products, so do not collapse them.
    has_explicit_gift_box = _pattern_matches(
        r"\bgift\s+box\b",
        text,
    )

    if (
        frozenset(meaningful_core) in SAME_PRODUCT_COMBINATIONS
        and not has_explicit_gift_box
    ):
        return False, meaningful_core

    # Multi-function products such as "2-in-1" or "3-in-1" describe
    # one physical product performing multiple functions, not a bundle.
    has_multi_function_term = _pattern_matches(
        r"\b\d+\s*(?:-\s*)?in\s*(?:-\s*)?\d+\b",
        text,
    )

    # Some listings describe a single multifunction cleansing bar
    # without explicitly using "2-in-1" or "3-in-1".
    has_cleansing_bar_combination = (
        _pattern_matches(r"\bshampoo\s+body\s+wash\s+bar\b", text)
        or _pattern_matches(r"\bbody\s+wash\s+bar\b.*\bsolid\s+shampoo\b", text)
    )

    # An explicit set/duo indicates separate products even when the title
    # also contains "2-in-1" or "3-in-1" marketing language.
    has_explicit_product_set = _pattern_matches(
        r"\b(?:set|duo)\b",
        text,
    )

    if (
        has_multi_function_term or has_cleansing_bar_combination
    ) and not has_explicit_product_set:
        return False, meaningful_core
    # "or" indicates an either/or product choice rather than
    # multiple products being sold together.
    has_either_or_term = _pattern_matches(
        r"\b(?:shampoo|conditioner)\s+or\s+(?:shampoo|conditioner)\b"
        r"|\b(?:shampoo|conditioner)\s+bar\s+or\s+"
        r"(?:shampoo|conditioner)\s+bar\b"
        r"|\b(?:shampoo|conditioner|body\s+wash)\s+"
        r"(?:shampoo|conditioner|body\s+wash)\s+or\s+"
        r"(?:shampoo|conditioner|body\s+wash)\b",
        text,
    )

    if has_either_or_term:
        return False, meaningful_core

    if len(meaningful_core) >= 2:
        return True, meaningful_core
    # Explicit bundle language does not create a bundle by itself; it
    # still requires at least two independent core product categories.
    has_bundle_term = any(
        _pattern_matches(rule.pattern, text)
        for rule in BUNDLE_TERMS
    )

    if has_bundle_term and len(meaningful_core) >= 2:
        return True, meaningful_core

    return False, meaningful_core


# ============================================================================
# CONFIDENCE
# ============================================================================

def _confidence_from_score(
    score: float,
    second_score: float,
    *,
    is_bundle: bool = False,
) -> float:
    """
    Convert weighted evidence into a conservative confidence.

    This is intentionally NOT:
        confidence = min(score / 100, 1)

    Confidence depends on:
        - amount of evidence
        - gap between first and second candidate
        - bundle ambiguity
    """

    if score <= 0:
        return 0.0

    # Base confidence.
    if score >= 70:
        confidence = 0.97
    elif score >= 55:
        confidence = 0.95
    elif score >= 40:
        confidence = 0.93
    elif score >= 30:
        confidence = 0.90
    elif score >= 20:
        confidence = 0.84
    elif score >= 12:
        confidence = 0.70
    elif score >= 6:
        confidence = 0.58
    else:
        confidence = 0.47

    # Ambiguous competing categories reduce confidence.
    gap = score - second_score

    if gap < 5:
        confidence -= 0.15
    elif gap < 10:
        confidence -= 0.08
    elif gap < 20:
        confidence -= 0.03

    if is_bundle:
        confidence -= 0.08

    return round(max(0.0, min(confidence, 0.99)), 2)


# ============================================================================
# MAIN CLASSIFIER
# ============================================================================

def classify_product(
    title: str,
    description: Optional[str] = None,
    tags: Optional[Sequence[str]] = None,
) -> ClassificationResult:
    """
    Classify an Etsy listing.

    Parameters
    ----------
    title:
        Etsy listing title.

    description:
        Optional description. Currently used only as secondary evidence.
        The title remains the strongest signal.

    tags:
        Optional Etsy tags.

    Returns
    -------
    ClassificationResult
    """

    normalized_title = normalize_for_matching(title)
    # ------------------------------------------------------------------------
    # NON-PRODUCT SUPPLY DETECTION
    # ------------------------------------------------------------------------

    # These are listings for soap-making materials/equipment, not finished
    # soap products. They should not be classified as SOAP.
    # These are listings for supplies, tools, containers, digital products,
    # ------------------------------------------------------------------------
    # NON-PRODUCT SUPPLY / LISTING DETECTION
    # ------------------------------------------------------------------------

    # Listings for supplies, tools, containers, digital products,
    # ingredients, or other non-finished-product items.
    if any(
        _pattern_matches(pattern, normalized_title)
        for pattern in (
            *NON_PRODUCT_SUPPLY_PATTERNS,
            *NON_PRODUCT_LISTING_PATTERNS,
        )
    ):
        return ClassificationResult(
            product_type=OTHER,
            confidence=0.0,
            evidence=[],
            scores={},
            alternatives={},
            normalized_title=normalized_title,
        )

    if not normalized_title:
        return ClassificationResult(
            product_type=REVIEW,
            confidence=0.0,
            evidence=[],
            scores={},
            alternatives={},
            normalized_title="",
        )

    # ------------------------------------------------------------------------
    # REVIEW / RECORD DETECTION
    # ------------------------------------------------------------------------

    review_score, review_evidence = _detect_review(normalized_title)

    if review_score >= 40:
        return ClassificationResult(
            product_type=REVIEW,
            confidence=0.93,
            evidence=review_evidence,
            scores={REVIEW: review_score},
            alternatives={},
            normalized_title=normalized_title,
        )

    # ------------------------------------------------------------------------
    # BUILD SEARCH TEXT
    # ------------------------------------------------------------------------
    #
    # Title is weighted most heavily.
    #
    # Description/tags are deliberately secondary so a huge description
    # containing unrelated product names cannot overwhelm the title.
    # ------------------------------------------------------------------------

    title_text = normalized_title

    secondary_parts: List[str] = []

    if description:
        secondary_parts.append(
            normalize_for_matching(description)
        )

    if tags:
        secondary_parts.extend(
            normalize_for_matching(tag)
            for tag in tags
            if tag
        )

    secondary_text = " ".join(secondary_parts)

    # ------------------------------------------------------------------------
    # SCORE PRODUCT TYPES
    # ------------------------------------------------------------------------

    scores: Dict[str, float] = {}
    evidence_by_type: Dict[str, List[str]] = {}

    for product_type in PRODUCT_RULES:
        score, evidence = _collect_matches(
            product_type,
            title_text,
        )

        # Secondary text contributes a deliberately small amount.
        #
        # This is useful when:
        #   title = "Goat Milk Bar"
        #   description = "handmade cold process soap..."
        #
        # but cannot overpower title evidence.
        if secondary_text:
            secondary_score, secondary_evidence = _collect_matches(
                product_type,
                secondary_text,
            )

            score += min(secondary_score * 0.15, 8.0)

            for item in secondary_evidence:
                if item not in evidence:
                    evidence.append(item)

        if score > 0:
            scores[product_type] = round(score, 2)
            evidence_by_type[product_type] = evidence

    # ------------------------------------------------------------------------
    # REMOVE GENERIC SOAP SIGNALS
    # ------------------------------------------------------------------------

    # A title that is literally only a weak phrase such as "The soap" or
    # "soap" is not enough to establish a product listing. This prevents the
    # generic product-name construction rule from turning incidental prose
    # into a SOAP classification.
    if title_text in WEAK_SOAP_PHRASES or title_text in WEAK_GENERIC_PHRASES:
        scores.pop(SOAP, None)
        evidence_by_type.pop(SOAP, None)

    if SOAP in evidence_by_type:
        evidence_by_type[SOAP] = _remove_weak_soap_evidence(
            evidence_by_type[SOAP],
            title_text,
        )

        # Recalculate SOAP score if only generic construction evidence exists.
        #
        # This prevents:
        #
        #   "The soap"
        #
        # from behaving like:
        #
        #   "Handmade Goat Milk Soap Bar"
        #
        soap_evidence = evidence_by_type[SOAP]

        if not soap_evidence:
            scores.pop(SOAP, None)
            evidence_by_type.pop(SOAP, None)

    # ------------------------------------------------------------------------
    # SPECIAL CASE: ACCESSORY OVERRIDES SOAP
    # ------------------------------------------------------------------------

    if SOAP_ACCESSORY in scores:
        accessory_score = scores[SOAP_ACCESSORY]
        strong_soap = _has_strong_soap_evidence(title_text)

        # "Soap dish", "soap saver", etc. are accessories even though
        # they contain the word soap.
        if accessory_score >= 35 and not strong_soap:
            scores.pop(SOAP, None)
            evidence_by_type.pop(SOAP, None)

        # If the listing clearly describes finished soap, prefer SOAP
        # over accessory evidence such as a soap saver bag.
        elif strong_soap and SOAP in scores:
            scores[SOAP] = max(scores[SOAP], accessory_score + 0.01)

    # ------------------------------------------------------------------------
    # SPECIAL CASE: DISH SOAP OVERRIDES GENERIC SOAP
    # ------------------------------------------------------------------------

    if DISH_SOAP in scores:
        dish_score = scores[DISH_SOAP]

        if dish_score >= 50:
            scores.pop(SOAP, None)
            evidence_by_type.pop(SOAP, None)

    # ------------------------------------------------------------------------
    # NO MEANINGFUL EVIDENCE
    # ------------------------------------------------------------------------

    if not scores:
        return ClassificationResult(
            product_type=OTHER,
            confidence=0.0,
            evidence=[],
            scores={},
            alternatives={},
            normalized_title=normalized_title,
        )

    # ------------------------------------------------------------------------
    # SORT CANDIDATES
    # ------------------------------------------------------------------------

    sorted_scores = sorted(
        scores.items(),
        key=lambda item: (
            item[1],
            -PRODUCT_PRIORITY.index(item[0])
            if item[0] in PRODUCT_PRIORITY
            else -999,
        ),
        reverse=True,
    )

    best_type, best_score = sorted_scores[0]

    second_score = (
        sorted_scores[1][1]
        if len(sorted_scores) > 1
        else 0.0
    )

    # ------------------------------------------------------------------------
    # BUNDLE DETECTION
    # ------------------------------------------------------------------------

    is_bundle, bundle_types = _detect_bundle(
        title_text,
        scores,
    )

    # We only promote to BUNDLE when multiple independent product
    # categories are strongly represented.
    if is_bundle and len(bundle_types) >= 2:
        bundle_scores = {
            product_type: scores[product_type]
            for product_type in bundle_types
            if product_type in scores
        }

        # The bundle confidence is based on the weakest meaningful
        # component, because every component needs evidence.
        weakest_score = min(bundle_scores.values())

        confidence = _confidence_from_score(
            weakest_score,
            0,
            is_bundle=True,
        )

        bundle_evidence: List[str] = []

        for product_type in bundle_types:
            for item in evidence_by_type.get(product_type, []):
                if item not in bundle_evidence:
                    bundle_evidence.append(item)

        return ClassificationResult(
            product_type=BUNDLE,
            confidence=confidence,
            evidence=bundle_evidence,
            scores=scores,
            alternatives={
                product_type: round(score, 2)
                for product_type, score in sorted_scores
            },
            is_bundle=True,
            bundle_types=bundle_types,
            normalized_title=normalized_title,
        )

    # ------------------------------------------------------------------------
    # FINAL CONFIDENCE
    # ------------------------------------------------------------------------

    confidence = _confidence_from_score(
        best_score,
        second_score,
    )

    alternatives = {
        product_type: round(score, 2)
        for product_type, score in sorted_scores[1:]
    }

    return ClassificationResult(
        product_type=best_type,
        confidence=confidence,
        evidence=evidence_by_type.get(best_type, []),
        scores={
            product_type: round(score, 2)
            for product_type, score in sorted_scores
        },
        alternatives=alternatives,
        normalized_title=normalized_title,
    )


# ============================================================================
# RESEARCH FILTER
# ============================================================================

def matches_research_target(
    result: ClassificationResult,
    target_product: str,
) -> bool:
    """
    Determine whether a classified listing belongs to the current
    research target.

    IMPORTANT:
        This is deliberately separate from classify_product().
    """

    target = str(target_product).strip().upper()

    if not target:
        return False

    target_aliases = {
        "BODY BUTTER": BODY_BUTTER,
        "BODY CREAM": BODY_CREAM,
        "BODY SCRUB": BODY_SCRUB,
        "SUGAR SCRUB": SUGAR_SCRUB,
        "BODY WASH": BODY_WASH,
        "SOAP ACCESSORY": SOAP_ACCESSORY,
        "DISH SOAP": DISH_SOAP,
    }

    target = target_aliases.get(target, target)

    return result.product_type == target


# ============================================================================
# SIMPLE COMPATIBILITY API
# ============================================================================
#
# These functions make it easier for existing code in EtsyResearchStudio
# to transition without immediately rewriting every caller.
# ============================================================================

def classify_title(title: str) -> ClassificationResult:
    """
    Compatibility wrapper for title-only classification.
    """

    return classify_product(title)


def classify(
    title: str,
    description: Optional[str] = None,
    tags: Optional[Sequence[str]] = None,
) -> ClassificationResult:
    """
    General compatibility wrapper.
    """

    return classify_product(
        title=title,
        description=description,
        tags=tags,
    )


# ============================================================================
# TEST DATA
# ============================================================================

TEST_CASES: Tuple[str, ...] = (
    "Handmade Lavender Goat Milk Soap",
    "Natural Cold Process Tallow Soap Bar",
    "Organic Unscented Soap",
    "Rosemary Mint Shampoo Bar",
    "Solid Shampoo Bar for Dry Hair",
    "Moisturizing Body Lotion with Tallow",
    "Whipped Tallow Body Butter",
    "Rich Tallow Body Cream",
    "Exfoliating Coffee Body Scrub",
    "Brown Sugar Vanilla Sugar Scrub",
    "Handmade Beeswax Candle",
    "Lavender Soy Candle",
    "Goat Milk Soap and Soap Saver Set",
    "Soap Gift Box with Lotion and Body Butter",
    "Shampoo Bar with Conditioner",
    "Handmade Soap Making Supplies",
    "Soap Mold with Soap Dish",
    "Soap Saver Bag",
    "Tallow",
    "Natural Handmade",
    "Lavender",
    "The Best Soap",
    "Soap Gift Set",
    "Bath and Body Collection",
    "Handmade Self Care Gift Box",
)
# ============================================================================
# TEST RUNNER
# ============================================================================

def run_classifier_tests() -> None:
    """
    Run deterministic local classifier tests.
    """

    print("=" * 100)
    print("PRODUCT CLASSIFIER TEST")
    print("=" * 100)

    for title in TEST_CASES:
        result = classify_product(title)

        print()
        print(f"TITLE       : {title}")
        print(f"CLASS       : {result.product_type}")
        print(f"CONFIDENCE  : {result.confidence}")
        print(f"EVIDENCE    : {result.evidence}")
        print(f"SCORES      : {result.scores}")

        if result.alternatives:
            print(f"ALTERNATIVE : {result.alternatives}")

        if result.is_bundle:
            print(f"BUNDLE      : {result.bundle_types}")

    print()
    print("=" * 100)


# ============================================================================
# CLI
# ============================================================================

if __name__ == "__main__":
    run_classifier_tests()