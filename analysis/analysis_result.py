from dataclasses import dataclass, field
from typing import Any


@dataclass
class AnalysisResult:
    """Unified model for all analyzer outputs."""
    success: bool
    analyzer_name: str
    intent: str
    confidence: str  # "high", "medium", "low"
    rows_scanned: int
    execution_time_ms: float
    evidence: dict[str, Any]
    repository_methods: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "analyzer_name": self.analyzer_name,
            "intent": self.intent,
            "confidence": self.confidence,
            "rows_scanned": self.rows_scanned,
            "execution_time_ms": self.execution_time_ms,
            "evidence": self.evidence,
            "repository_methods": self.repository_methods,
            "warnings": self.warnings,
            "data": self.data,
            "message": self.message
        }
