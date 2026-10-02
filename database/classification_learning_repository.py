from __future__ import annotations

import json

from database.repository_base import BaseRepository


class ClassificationLearningRepository(BaseRepository):
    """Persistent storage for learned product-classification knowledge."""

    MAX_EXAMPLES = 10

    def create_table(self) -> None:
        cursor = self.connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS classification_knowledge (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                term TEXT NOT NULL,
                category TEXT NOT NULL,
                knowledge_type TEXT NOT NULL DEFAULT 'term',
                confidence REAL NOT NULL DEFAULT 0.0,
                times_seen INTEGER NOT NULL DEFAULT 1,
                approved INTEGER NOT NULL DEFAULT 0,
                rejected INTEGER NOT NULL DEFAULT 0,
                example_listing TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(term COLLATE NOCASE, category, knowledge_type)
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_classification_knowledge_term
            ON classification_knowledge(term)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_classification_knowledge_category
            ON classification_knowledge(category)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_classification_knowledge_pending
            ON classification_knowledge(approved, rejected, times_seen DESC)
        """)

        self.connection.commit()

    def _load_examples(self, value: str | None) -> list[str]:
        if not value:
            return []

        try:
            data = json.loads(value)

            if isinstance(data, list):
                return [
                    str(item).strip()
                    for item in data
                    if str(item).strip()
                ]
        except (json.JSONDecodeError, TypeError):
            pass

        return [value.strip()] if value.strip() else []

    def _store_examples(
        self,
        existing: str | None,
        new_example: str | None,
    ) -> str | None:
        examples = self._load_examples(existing)

        if new_example:
            new_example = new_example.strip()

            if new_example and new_example not in examples:
                examples.append(new_example)

        examples = examples[:self.MAX_EXAMPLES]

        if not examples:
            return None

        return json.dumps(examples, ensure_ascii=False)

    def record_observation(
        self,
        term: str,
        category: str,
        knowledge_type: str = "term",
        confidence: float = 0.0,
        example_listing: str | None = None,
        commit: bool = True,
    ) -> None:
        term = term.strip()
        category = category.strip()
        knowledge_type = knowledge_type.strip()

        if not term or not category:
            return

        cursor = self.connection.cursor()

        cursor.execute("""
            SELECT id, example_listing
            FROM classification_knowledge
            WHERE term = ?
              AND category = ?
              AND knowledge_type = ?
            COLLATE NOCASE
        """, (
            term,
            category,
            knowledge_type,
        ))

        existing = cursor.fetchone()

        if existing:
            examples = self._store_examples(
                existing["example_listing"],
                example_listing,
            )

            cursor.execute("""
                UPDATE classification_knowledge
                SET
                    times_seen = times_seen + 1,
                    confidence = MAX(confidence, ?),
                    example_listing = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                confidence,
                examples,
                existing["id"],
            ))
        else:
            examples = self._store_examples(None, example_listing)

            cursor.execute("""
                INSERT INTO classification_knowledge (
                    term,
                    category,
                    knowledge_type,
                    confidence,
                    times_seen,
                    example_listing
                )
                VALUES (?, ?, ?, ?, 1, ?)
            """, (
                term,
                category,
                knowledge_type,
                confidence,
                examples,
            ))

        if commit:
            self.connection.commit()

    def increment_ai_analysis_count(
        self,
        candidate: str,
        proposed_category: str,
    ) -> None:
        """Increment the number of times an AI proposal was analyzed."""
        cursor = self.connection.cursor()

        cursor.execute(
            """
            UPDATE classification_knowledge
            SET analysis_count = analysis_count + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE term = ?
              AND category = ?
              AND knowledge_type = 'ai_proposal'
            """,
            (candidate.strip(), proposed_category.strip()),
        )

        self.connection.commit()

    def record_ai_proposal(
        self,
        candidate: str,
        proposed_category: str,
        confidence: float,
        reason: str = "",
        examples: list[str] | None = None,
        discovery_type: str = "",
        concept_description: str = "",
        evidence_summary: str = "",
        evidence_terms: list[str] | None = None,
        inferred_terms: list[str] | None = None,
        unsupported_claims: list[str] | None = None,
    ) -> None:
        """
        Store an AI discovery proposal without changing the
        listing-observation count.
        """
        import json

        candidate = candidate.strip()
        proposed_category = proposed_category.strip()

        if not candidate or not proposed_category:
            return

        proposal = json.dumps(
            {
                "discovery_type": discovery_type,
                "reason": reason,
                "concept_description": concept_description,
                "evidence_summary": evidence_summary,
                "evidence_terms": evidence_terms or [],
                "inferred_terms": inferred_terms or [],
                "unsupported_claims": unsupported_claims or [],
                "examples": examples or [],
            },
            ensure_ascii=False,
        )

        cursor = self.connection.cursor()

        cursor.execute(
            """
            SELECT id
            FROM classification_knowledge
            WHERE term = ?
              AND category = ?
              AND knowledge_type = 'ai_proposal'
            """,
            (candidate, proposed_category),
        )

        existing = cursor.fetchone()

        if existing:
            cursor.execute(
                """
                UPDATE classification_knowledge
                SET confidence = MAX(confidence, ?),
                    example_listing = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    float(confidence),
                    proposal,
                    existing["id"],
                ),
            )
        else:
            cursor.execute(
                """
                INSERT INTO classification_knowledge (
                    term,
                    category,
                    knowledge_type,
                    confidence,
                    times_seen,
                    approved,
                    rejected,
                    analysis_count,
                    example_listing
                )
                VALUES (?, ?, 'ai_proposal', ?, 0, 0, 0, 0, ?)
                """,
                (
                    candidate,
                    proposed_category,
                    float(confidence),
                    proposal,
                ),
            )

        self.connection.commit()

    def approve_ai_proposal(
                self,
                candidate: str,
                proposed_category: str,
        ) -> bool:
            """Approve an AI proposal."""
            cursor = self.connection.cursor()

            cursor.execute(
                """
                UPDATE classification_knowledge
                SET approved = 1,
                    rejected = 0,
                    updated_at = CURRENT_TIMESTAMP
                WHERE term = ?
                  AND category = ?
                  AND knowledge_type = 'ai_proposal'
                """,
                (
                    candidate.strip(),
                    proposed_category.strip(),
                ),
            )

            self.connection.commit()

            return cursor.rowcount > 0

    def promote_ai_examples(
        self,
        candidate: str,
        proposed_category: str,
    ) -> bool:
        """Promote discovery examples into approved semantic knowledge."""

        cursor = self.connection.cursor()

        cursor.execute(
            """
            SELECT example_listing, approved, rejected
            FROM classification_knowledge
            WHERE term = ?
              AND category = ?
              AND knowledge_type = 'ai_proposal'
            """,
            (
                candidate.strip(),
                proposed_category.strip(),
            ),
        )

        row = cursor.fetchone()

        if row is None:
            return False

        # Only explicitly approved proposals may become learned knowledge.
        if row["approved"] != 1 or row["rejected"] == 1:
            return False

        raw_examples = row["example_listing"]

        if not raw_examples:
            return False

        import json

        try:
            data = json.loads(raw_examples)
        except (TypeError, json.JSONDecodeError):
            return False

        if not isinstance(data, dict):
            return False

        examples = data.get("examples", [])

        if not isinstance(examples, list):
            return False

        stored = 0

        for example in examples:
            example = str(example).strip()

            if not example:
                continue

            cursor.execute(
                """
                INSERT INTO classification_knowledge (
                    term,
                    category,
                    knowledge_type,
                    confidence,
                    times_seen,
                    approved,
                    rejected,
                    analysis_count,
                    example_listing
                )
                VALUES (?, ?, 'semantic_example', 0.0, 1, 1, 0, 0, ?)
                ON CONFLICT(term COLLATE NOCASE, category, knowledge_type)
                DO UPDATE SET
                    times_seen = classification_knowledge.times_seen + 1,
                    approved = 1,
                    rejected = 0,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    example,
                    proposed_category.strip(),
                    example,
                ),
            )

            stored += 1

        self.connection.commit()

        return stored > 0

    def reject_ai_proposal(
                self,
                candidate: str,
                proposed_category: str,
        ) -> bool:
            """Reject an AI proposal."""
            cursor = self.connection.cursor()

            cursor.execute(
                """
                UPDATE classification_knowledge
                SET rejected = 1,
                    approved = 0,
                    updated_at = CURRENT_TIMESTAMP
                WHERE term = ?
                  AND category = ?
                  AND knowledge_type = 'ai_proposal'
                """,
                (
                    candidate.strip(),
                    proposed_category.strip(),
                ),
            )

            self.connection.commit()

            return cursor.rowcount > 0
    def get_approved_knowledge(self) -> list:
        """Return only explicitly approved learned knowledge."""
        cursor = self.connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM classification_knowledge
            WHERE approved = 1
              AND rejected = 0
            ORDER BY category, term
            """
        )

        return cursor.fetchall()



    def get_pending(self, minimum_seen: int = 3):
        cursor = self.connection.cursor()

        cursor.execute("""
            SELECT *
            FROM classification_knowledge
            WHERE approved = 0
              AND rejected = 0
              AND times_seen >= ?
            ORDER BY times_seen DESC, confidence DESC
        """, (minimum_seen,))

        return cursor.fetchall()
