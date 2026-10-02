from __future__ import annotations

import sqlite3
from typing import Any
import json


class SemanticExampleRepository:
    def __init__(self, database_path: str):
        self.database_path = database_path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection


    def import_approved_learning_examples(self) -> dict[str, int]:
        connection = self._connect()

        rows = connection.execute(
            """
            SELECT
                term,
                category,
                confidence,
                example_listing,
                knowledge_type
            FROM classification_knowledge
            WHERE approved = 1
              AND rejected = 0
              AND knowledge_type IN ('semantic_example', 'ai_proposal')
            ORDER BY id
            """
        ).fetchall()

        imported = 0
        existing = 0
        skipped = 0

        for row in rows:
            title = str(row["term"] or "").strip()
            category = str(row["category"] or "").strip()
            knowledge_type = str(row["knowledge_type"] or "").strip()

            proposal_data = {}

            try:
                proposal_data = json.loads(row["example_listing"] or "{}")
            except (TypeError, json.JSONDecodeError):
                proposal_data = {}

            concept_description = str(
                proposal_data.get("concept_description") or ""
            ).strip()

            reason = str(
                proposal_data.get("reason") or ""
            ).strip()

            evidence_summary = str(
                proposal_data.get("evidence_summary") or ""
            ).strip()

            examples = proposal_data.get("examples", [])

            if not isinstance(examples, list):
                examples = []

            semantic_parts = [
                title,
                category,
            ]

            if concept_description:
                semantic_parts.append(concept_description)

            if reason:
                semantic_parts.append(reason)

            if evidence_summary:
                semantic_parts.append(evidence_summary)

            if examples:
                semantic_parts.append(
                    "Example: " + str(examples[0]).strip()
                )

            semantic_text = ". ".join(
                part.rstrip(". ").strip()
                for part in semantic_parts
                if part and part.strip()
            )

            if not title or not category:
                skipped += 1
                continue

            if knowledge_type == "ai_proposal":
                listing_id = (
                    "concept:"
                    + category.lower().replace(" ", "_")
                    + ":"
                    + title.lower().replace(" ", "_")
                )
                source = "learned_concept"
            else:
                listing_id = (
                    "learned:"
                    + category.lower().replace(" ", "_")
                    + ":"
                    + title.lower().replace(" ", "_")
                )
                source = "learned"

            cursor = connection.execute(
                """
                INSERT INTO semantic_examples (
                    listing_id,
                    title,
                    category,
                    source,
                    source_confidence,
                    approved,
                    quality_status,
                    semantic_text
                )
                VALUES (?, ?, ?, ?, ?, 1, 'provisional', ?)
                ON CONFLICT(listing_id) DO UPDATE SET
                    title = excluded.title,
                    category = excluded.category,
                    source = excluded.source,
                    source_confidence = excluded.source_confidence,
                    semantic_text = excluded.semantic_text,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    listing_id,
                    title,
                    category,
                    source,
                    float(row["confidence"] or 0.0),
                    semantic_text,
                ),
            )

            if cursor.rowcount > 0:
                imported += 1
            else:
                existing += 1

        connection.commit()
        connection.close()

        return {
            "source_records": len(rows),
            "imported": imported,
            "existing": existing,
            "skipped": skipped,
        }

    def get_approved_examples(self) -> list[dict[str, Any]]:
        connection = self._connect()

        rows = connection.execute(
            """
            SELECT
                listing_id,
                title,
                category,
                source,
                source_confidence,
                approved,
                embedding,
                embedding_model,
                embedding_dimensions
            FROM semantic_examples
            WHERE approved = 1
            ORDER BY id
            """
        ).fetchall()

        connection.close()

        return [dict(row) for row in rows]


    def get_approved_example_by_title(
        self,
        title: str,
    ) -> dict[str, Any] | None:
        connection = self._connect()

        row = connection.execute(
            """
            SELECT
                listing_id,
                title,
                category,
                source,
                source_confidence,
                approved,
                quality_status,
                semantic_text,
                embedding,
                embedding_model,
                embedding_dimensions
            FROM semantic_examples
            WHERE approved = 1
              AND LOWER(title) = LOWER(?)
            LIMIT 1
            """,
            (title.strip(),),
        ).fetchone()

        connection.close()

        return dict(row) if row else None

    def get_examples_by_quality_status(
            self,
            quality_status: str,
    ) -> list[dict[str, Any]]:
        connection = self._connect()

        rows = connection.execute(
            """
            SELECT
                listing_id,
                title,
                category,
                source,
                source_confidence,
                approved,
                embedding,
                embedding_model,
                embedding_dimensions,
                quality_status
            FROM semantic_examples
            WHERE approved = 1
              AND quality_status = ?
            ORDER BY id
            """,
            (quality_status,),
        ).fetchall()

        connection.close()

        return [dict(row) for row in rows]

    def get_approved_learned_concepts(self) -> list[dict[str, Any]]:
        connection = self._connect()

        rows = connection.execute(
            """
            SELECT
                listing_id,
                title,
                category,
                source,
                source_confidence,
                approved,
                quality_status,
                semantic_text,
                embedding,
                embedding_model,
                embedding_dimensions
            FROM semantic_examples
            WHERE approved = 1
              AND source = 'learned_concept'
              AND embedding IS NOT NULL
            ORDER BY id
            """
        ).fetchall()

        connection.close()

        return [dict(row) for row in rows]


    def update_quality_status(
            self,
            listing_id: str,
            quality_status: str,
    ) -> bool:
        connection = self._connect()

        cursor = connection.execute(
            """
            UPDATE semantic_examples
            SET
                quality_status = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE listing_id = ?
            """,
            (
                quality_status,
                listing_id,
            ),
        )

        connection.commit()
        connection.close()

        return cursor.rowcount > 0

    def get_examples_without_embeddings(self) -> list[dict[str, Any]]:
        connection = self._connect()

        rows = connection.execute(
            """
            SELECT
                listing_id,
                title,
                category,
                source,
                source_confidence,
                  semantic_text
            FROM semantic_examples
            WHERE approved = 1
              AND embedding IS NULL
            ORDER BY id
            """
        ).fetchall()

        connection.close()

        return [dict(row) for row in rows]

    def update_semantic_text(
            self,
            listing_id: str,
            semantic_text: str,
    ) -> bool:
        connection = self._connect()

        cursor = connection.execute(
            """
            UPDATE semantic_examples
            SET
                semantic_text = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE listing_id = ?
            """,
            (
                semantic_text,
                listing_id,
            ),
        )

        connection.commit()
        connection.close()

        return cursor.rowcount > 0


    def save_embedding(
        self,
        listing_id: str,
        embedding: str,
        embedding_model: str,
        embedding_dimensions: int,
    ) -> bool:
        connection = self._connect()

        cursor = connection.execute(
            """
            UPDATE semantic_examples
            SET
                embedding = ?,
                embedding_model = ?,
                embedding_dimensions = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE listing_id = ?
            """,
            (
                embedding,
                embedding_model,
                embedding_dimensions,
                listing_id,
            ),
        )

        connection.commit()
        connection.close()

        return cursor.rowcount > 0

    def validate_provisional_examples(
            self,
            minimum_confidence: float = 0.90,
    ) -> dict[str, int]:
        from services.ai.product_classifier import classify_title

        connection = self._connect()

        rows = connection.execute(
            """
            SELECT
                listing_id,
                title,
                category
            FROM semantic_examples
            WHERE approved = 1
              AND quality_status = 'provisional'
            ORDER BY id
            """
        ).fetchall()

        validated = 0
        rejected = 0
        skipped = 0

        for row in rows:
            result = classify_title(row["title"])

            if (
                    result.product_type == row["category"]
                    and result.confidence >= minimum_confidence
            ):
                connection.execute(
                    """
                    UPDATE semantic_examples
                    SET
                        quality_status = 'validated',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE listing_id = ?
                    """,
                    (row["listing_id"],),
                )
                validated += 1

            elif result.product_type != row["category"]:
                rejected += 1

            else:
                skipped += 1

        connection.commit()
        connection.close()

        return {
            "checked": len(rows),
            "validated": validated,
            "rejected": rejected,
            "skipped": skipped,
        }

    def count(self) -> int:
        connection = self._connect()

        count = connection.execute(
            "SELECT COUNT(*) FROM semantic_examples"
        ).fetchone()[0]

        connection.close()

        return count

    def count_without_embeddings(self) -> int:
        connection = self._connect()

        count = connection.execute(
            """
            SELECT COUNT(*)
            FROM semantic_examples
            WHERE approved = 1
              AND embedding IS NULL
            """
        ).fetchone()[0]

        connection.close()

        return count

