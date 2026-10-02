from __future__ import annotations

from typing import Any

import requests


class EmbeddingProvider:
    """Generate local text embeddings through Ollama."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "embeddinggemma",
        timeout: int = 120,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def embed(self, text: str) -> list[float]:
        """Return an embedding vector for one piece of text."""
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text must be a non-empty string")

        response = requests.post(
            f"{self.base_url}/api/embed",
            json={
                "model": self.model,
                "input": text,
            },
            timeout=self.timeout,
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        embeddings = data.get("embeddings")

        if not embeddings or not isinstance(embeddings, list):
            raise ValueError("Ollama response did not contain embeddings")

        vector = embeddings[0]

        if not isinstance(vector, list) or not vector:
            raise ValueError("Ollama returned an invalid embedding vector")

        return [float(value) for value in vector]

    def test_connection(self) -> dict[str, Any]:
        """Verify that the configured embedding model is usable."""
        vector = self.embed("handmade body scrub")

        return {
            "model": self.model,
            "dimensions": len(vector),
            "status": "ok",
        }
