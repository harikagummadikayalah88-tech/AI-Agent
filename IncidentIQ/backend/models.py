"""
Pydantic models used across the IncidentIQ backend.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
import uuid


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


class IncidentCreate(BaseModel):
    title: str
    error_message: str
    service: str
    severity: str = Field(default="medium")  # low | medium | high | critical
    environment: str = Field(default="production")
    description: Optional[str] = ""


class Incident(IncidentCreate):
    id: str
    status: str = "open"  # open | resolved
    created_at: str
    root_cause: Optional[str] = None
    solution: Optional[str] = None
    lessons_learned: Optional[str] = None
    resolved_at: Optional[str] = None


class ResolveIncident(BaseModel):
    root_cause: str
    solution: str
    lessons_learned: Optional[str] = ""
    resolution_status: str = "resolved"  # resolved | resolved_partial | wont_fix


class MemoryRecord(BaseModel):
    id: str
    incident_id: str
    title: str
    error_message: str
    service: str
    severity: str
    environment: str
    root_cause: str
    solution: str
    lessons_learned: Optional[str] = ""
    outcome: str = "resolved"
    created_at: str


class RecallResult(BaseModel):
    record: MemoryRecord
    score: float
    matched_terms: List[str] = []


class AnalyzeResponse(BaseModel):
    incident: Incident
    possible_causes: List[str]
    investigation_steps: List[str]
    has_memory_match: bool
    recall_results: List[RecallResult]
    recommendation: str
    confidence: str  # low | medium | high
