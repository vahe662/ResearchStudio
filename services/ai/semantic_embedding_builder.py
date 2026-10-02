from __future__ import annotations

import argparse
import json
import os
import sys
import time

import requests

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.database import DATABASE
from services.ai.semantic_example_repository import SemanticExampleRepository


class SemanticEmbeddingBuilder:
    def __init__(
        self,
        database_path: str,
        model: str = "embeddinggemma",
        batch_size: int = 32,
        timeout: int = 120,
    ):
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1.")

        self.repository = SemanticExampleRepository(database_path)
        self.model = model
        self.batch_size = batch_size
        self.timeout = timeout
        self.embed_url = "http://localhost:11434/api/embed"

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        response = requests.post(
            self.embed_url,
            json={
                "model": self.model,
                "input": texts,
            },
            timeout=self.timeout,
        )

        response.raise_for_status()

        data = response.json()
        embeddings = data.get("embeddings")

        if not isinstance(embeddings, list):
            raise RuntimeError("Ollama response did not contain embeddings.")

        if len(embeddings) != len(texts):
            raise RuntimeError(
                f"Ollama returned {len(embeddings)} embeddings "
                f"for {len(texts)} input texts."
            )

        for index, vector in enumerate(embeddings):
            if not isinstance(vector, list) or not vector:
                raise RuntimeError(
                    f"Invalid embedding at batch position {index}."
                )

        return embeddings

    def build(self, limit: int | None = None) -> dict:
        examples = self.repository.get_examples_without_embeddings()

        if limit is not None:
            examples = examples[:limit]

        total = len(examples)
        processed = 0
        failed = 0
        batches = 0
        start_time = time.time()

        print(f"Examples to process: {total}")
        print(f"Batch size: {self.batch_size}")
        print(f"Model: {self.model}")

        for batch_start in range(0, total, self.batch_size):
            batch = examples[
                batch_start:batch_start + self.batch_size
            ]

            batch_number = batches + 1
            batches += 1

            print(
                f"\nBatch {batch_number}: "
                f"{len(batch)} examples"
            )

            try:
                texts = [
                    example.get("semantic_text") or example["title"]
                    for example in batch
                ]
                embeddings = self._embed_batch(texts)

                for example, vector in zip(batch, embeddings):
                    saved = self.repository.save_embedding(
                        listing_id=example["listing_id"],
                        embedding=json.dumps(vector),
                        embedding_model=self.model,
                        embedding_dimensions=len(vector),
                    )

                    if not saved:
                        raise RuntimeError(
                            "Could not save embedding for listing "
                            f"{example['listing_id']}"
                        )

                    processed += 1

                print(
                    f"Batch {batch_number} OK | "
                    f"Processed: {processed}/{total}"
                )

            except Exception as exc:
                failed += len(batch)

                print(
                    f"Batch {batch_number} FAILED | "
                    f"{len(batch)} examples | {exc}"
                )

        elapsed = time.time() - start_time
        remaining = self.repository.count_without_embeddings()

        result = {
            "requested": total,
            "processed": processed,
            "failed": failed,
            "batches": batches,
            "remaining": remaining,
            "elapsed_seconds": round(elapsed, 2),
        }

        print("\nEMBEDDING BUILD SUMMARY")

        for key, value in result.items():
            print(f"{key}: {value}")

        return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build semantic embeddings for Etsy research examples."
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Number of titles sent to Ollama per request.",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of examples to process.",
    )

    parser.add_argument(
        "--model",
        default="embeddinggemma",
        help="Ollama embedding model.",
    )

    args = parser.parse_args()

    builder = SemanticEmbeddingBuilder(
        DATABASE,
        model=args.model,
        batch_size=args.batch_size,
    )

    builder.build(limit=args.limit)


if __name__ == "__main__":
    main()
