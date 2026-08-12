"""
agent.py
--------
The "AI Agent / LLM" box in the architecture diagram.

Orchestrates:
  1. incident_analyzer -> generic possible causes / investigation steps
  2. hindsight_memory.recall -> search long-term memory for similar past incidents
  3. Combine both into a single recommendation + confidence level

Swap-in note: if/when an LLM API call replaces the rule-based analyzer,
this is the only file that needs to call out to it - it already receives
the incident + recall_results and just needs to format a prompt instead
of string-templating the recommendation.
"""
from __future__ import annotations

from typing import List

import hindsight_memory
import incident_analyzer
from models import Incident, RecallResult


def build_recommendation(incident: Incident, recall_results: List[RecallResult]) -> tuple[str, str]:
    """Return (recommendation_text, confidence)."""
    if not recall_results:
        return (
            "No similar past incidents found in memory. Follow the general "
            "investigation steps below, and once resolved, record the root "
            "cause and solution so IncidentIQ can recognize this pattern "
            "next time.",
            "low",
        )

    best = recall_results[0]
    rec = best.record
    confidence = "high" if best.score >= 0.5 else "medium"

    text = (
        f"Similar incident found in memory (match score {best.score:.2f}). "
        f"A previous \"{rec.service}\" incident — \"{rec.title}\" — had root "
        f"cause: {rec.root_cause}. The successful fix was: {rec.solution}. "
        f"Recommendation: verify whether the same root cause applies here "
        f"before starting a fresh investigation."
    )
    if rec.lessons_learned:
        text += f" Lesson from last time: {rec.lessons_learned}"
    return text, confidence


def analyze_incident(incident: Incident) -> dict:
    possible_causes, investigation_steps = incident_analyzer.analyze(
        incident.title, incident.error_message
    )

    recall_results = hindsight_memory.recall(
        query_title=incident.title,
        query_error_message=incident.error_message,
        service=incident.service,
        top_k=3,
    )

    recommendation, confidence = build_recommendation(incident, recall_results)

    return {
        "possible_causes": possible_causes,
        "investigation_steps": investigation_steps,
        "has_memory_match": len(recall_results) > 0,
        "recall_results": recall_results,
        "recommendation": recommendation,
        "confidence": confidence,
    }


def learn_from_resolution(incident: Incident) -> "hindsight_memory.MemoryRecord":
    """Store the resolved incident into Hindsight (Retain operation)."""
    return hindsight_memory.retain(
        incident_id=incident.id,
        title=incident.title,
        error_message=incident.error_message,
        service=incident.service,
        severity=incident.severity,
        environment=incident.environment,
        root_cause=incident.root_cause or "",
        solution=incident.solution or "",
        lessons_learned=incident.lessons_learned or "",
        outcome="resolved",
    )
