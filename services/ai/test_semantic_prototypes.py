from __future__ import annotations

import os
import sys

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.database import DATABASE
from services.ai.semantic_prototype_classifier import SemanticPrototypeClassifier


TEST_TITLES = [
    "Handcrafted Lavender Cold Process Soap Bar",
    "Natural Solid Shampoo Bar for Dry Hair",
    "Deep Conditioning Hair Treatment Bar",
    "Whipped Shea Body Butter",
    "Rich Moisturizing Body Cream",
    "Lightweight Daily Hand and Body Lotion",
    "Sugar Exfoliating Body Scrub",
    "Natural Exfoliating Body Polish",
    "Nourishing Herbal Balm for Skin",
    "Gentle Creamy Body Wash",
    "Vanilla Soy Wax Scented Candle",
    "Handmade Soap Dish with Drainage",
    "Liquid Dish Soap Concentrate",
    "Luxury Hair and Body Care Gift Set",
    "Moisturizing Skin Polish",
]


classifier = SemanticPrototypeClassifier(DATABASE)

print("Building semantic prototypes...")
prototypes = classifier.build_prototypes()

print(f"Categories: {len(prototypes)}")
print()

for number, title in enumerate(TEST_TITLES, start=1):
    print("=" * 80)
    print(f"{number}. {title}")

    result = classifier.classify(
        title,
        prototypes=prototypes,
    )

    print(
        f"Prediction: {result['product_type']} "
        f"(confidence={result['confidence']})"
    )
    print(f"Second score: {result['second_score']}")
    print(f"Margin: {result['margin']}")
    print(f"Decision: {result['decision']}")

    print("Top scores:")

    for category, score in list(
        result["scores"].items()
    )[:5]:
        print(f"  {category}: {score}")

    print("Alternatives:")

    for alternative in result["alternatives"]:
        print(
            f"  {alternative['product_type']}: "
            f"{alternative['confidence']}"
        )
