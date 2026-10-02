from __future__ import annotations

import json

from services.ai.providers.ollama_provider import OllamaProvider


class DiscoveryAnalyzer:
    """Use Ollama to analyze recurring unknown product concepts."""

    SYSTEM_PROMPT = """
You are analyzing Etsy product-classification discoveries.

The deterministic classifier could not classify the supplied listings.

Your job is to determine what the recurring phrase most likely represents.

You must choose from these existing product categories when appropriate:
SOAP
SHAMPOO
CONDITIONER
BODY_WASH
LOTION
BALM
BODY_BUTTER
BODY_CREAM
BODY_SCRUB
SUGAR_SCRUB
CANDLE
SOAP_ACCESSORY
DISH_SOAP
BUNDLE
OTHER

If the phrase appears to represent a genuinely different product type,
return NEW_CATEGORY.

Do not invent a category merely because a phrase is unusual.

Return ONLY valid JSON with exactly these fields:

{
  "candidate": "string",
  "proposed_category": "string",
  "confidence": 0.0,
  "is_new_category": false,
  "reason": "string",
  "alternatives": [
    {
      "category": "string",
      "confidence": 0.0
    }
  ]
}

Confidence must be between 0.0 and 1.0.
"""

    def __init__(
        self,
        model: str = OllamaProvider.DEFAULT_MODEL,
        base_url: str = OllamaProvider.DEFAULT_BASE_URL,
    ) -> None:
        self.provider = OllamaProvider(
            base_url=base_url,
            model=model,
        )

    def analyze(self, candidate: dict) -> dict:
        """Analyze one discovery candidate."""
        term = str(candidate.get("term", "")).strip()
        examples = candidate.get("examples", [])

        if not term:
            raise ValueError("Discovery candidate has no term.")

        if not isinstance(examples, list):
            examples = [str(examples)]

        examples = [
            str(example).strip()
            for example in examples
            if str(example).strip()
        ]

        user_prompt = (
            f"Candidate phrase: {term}\n"
            f"Current classifier result: "
            f"{candidate.get('current_category', 'UNKNOWN')}\n"
            f"Times observed: {candidate.get('times_seen', 0)}\n"
            f"Examples:\n"
            + "\n".join(f"- {example}" for example in examples)
        )

        response = self.provider.generate(
            self.SYSTEM_PROMPT,
            user_prompt,
        )

        return self._parse_response(response)

    @staticmethod
    def _parse_response(response: str) -> dict:
        try:
            data = json.loads(response)
        except json.JSONDecodeError as error:
            raise RuntimeError(
                "Ollama returned non-JSON discovery analysis."
            ) from error

        if not isinstance(data, dict):
            raise RuntimeError(
                "Ollama discovery analysis must be a JSON object."
            )

        required = {
            "candidate",
            "proposed_category",
            "confidence",
            "is_new_category",
            "reason",
            "alternatives",
        }

        missing = required - set(data)

        if missing:
            raise RuntimeError(
                f"Ollama discovery analysis is missing fields: "
                f"{sorted(missing)}"
            )

        return data

    def close(self) -> None:
        """Compatibility hook for future provider resources."""
        return None
