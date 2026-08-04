from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional

@dataclass
class AnalysisResult:
    """Unified model for all analyzer outputs."""
    success: bool
    analyzer_name: str
    intent: str
    confidence: str  # "high", "medium", "low"
    rows_scanned: int
    execution_time_ms: float
    evidence: Dict[str, Any]
    repository_methods: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    data: Dict[str, Any] = field(default_factory=dict)
    message: str = ""

    def to_dict(self) -> Dict[str, Any]:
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
