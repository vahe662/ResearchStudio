import json
from typing import Dict, Any, List
from analysis.analysis_result import AnalysisResult

class AnswerFormatter:
    """Standardizes AI answers based on AnalysisResult."""

    @staticmethod
    def format_context_for_llm(results: List[AnalysisResult]) -> str:
        """Formats multiple AnalysisResults for inclusion in LLM context."""
        context_parts = []
        for res in results:
            context_parts.append(f"--- {res.analyzer_name} ---")
            
            if not res.success:
                 context_parts.append(f"STATUS: {res.message}")
            
            context_parts.append(f"Confidence: {res.confidence.upper()}")
            
            # Evidence block
            context_parts.append("EVIDENCE:")
            for k, v in res.evidence.items():
                label = k.replace('_', ' ').title()
                context_parts.append(f"  - {label}: {v}")
            
            if res.warnings:
                context_parts.append("WARNINGS:")
                for w in res.warnings:
                    context_parts.append(f"  - {w}")

            context_parts.append("DATA:")
            # Remove metadata from the main result dump for the LLM
            context_parts.append(json.dumps(res.data, indent=2))
            context_parts.append("")

        return "\n".join(context_parts)

    @staticmethod
    def format_ui_answer(response: str, results: List[AnalysisResult]) -> str:
        """Appends a standardized evidence block to the AI response for the UI."""
        if not results:
            return response

        evidence_html = "<br><br><div style='color: #666; font-size: 11px; border-top: 1px solid #eee; padding-top: 8px;'>"
        evidence_html += "<b>RESEARCH STUDIO EVIDENCE</b><br>"
        
        for res in results:
            evidence_html += f"<b>{res.analyzer_name}</b> | Confidence: {res.confidence.upper()}<br>"
            evidence_line = []
            for k, v in res.evidence.items():
                label = k.replace('_', ' ').title()
                evidence_line.append(f"{label}: {v}")
            evidence_html += " | ".join(evidence_line) + "<br>"
            
            if res.warnings:
                evidence_html += f"<span style='color: #a44;'>Warnings: {', '.join(res.warnings)}</span><br>"
        
        evidence_html += "</div>"
        return response + evidence_html
