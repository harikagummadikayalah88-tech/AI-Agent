"""
main.py
-------
FastAPI application for IncidentIQ.

Endpoints:
  POST   /api/incidents                 create a new incident
  GET    /api/incidents                 list all incidents
  GET    /api/incidents/{id}            get one incident
  POST   /api/incidents/{id}/analyze    run AI analysis + Hindsight recall
  POST   /api/incidents/{id}/resolve    resolve incident + retain to Hindsight
  GET    /api/memory                    list all Hindsight memory records
  GET    /api/memory/stats              dashboard stats
  POST   /api/memory/seed               load sample incidents into memory
  POST   /api/memory/reset              wipe all memory + incidents (demo reset)

Also serves the static frontend dashboard at /
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from typing import Dict, List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import agent
import hindsight_memory
from models import (
    AnalyzeResponse,
    Incident,
    IncidentCreate,
    ResolveIncident,
    new_id,
)

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
INCIDENTS_PATH = os.path.join(DATA_DIR, "incidents_store.json")
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

_LOCK = threading.Lock()

app = FastAPI(title="IncidentIQ API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Simple JSON-file backed incident store (stands in for the SQLite app DB)
# ---------------------------------------------------------------------------
def _ensure_store() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(INCIDENTS_PATH):
        with open(INCIDENTS_PATH, "w") as f:
            json.dump([], f)


def _read_incidents() -> List[dict]:
    _ensure_store()
    with open(INCIDENTS_PATH, "r") as f:
        return json.load(f)


def _write_incidents(items: List[dict]) -> None:
    with open(INCIDENTS_PATH, "w") as f:
        json.dump(items, f, indent=2)


def _get_incident_or_404(incident_id: str) -> Incident:
    items = _read_incidents()
    for it in items:
        if it["id"] == incident_id:
            return Incident(**it)
    raise HTTPException(status_code=404, detail="Incident not found")


def _save_incident(incident: Incident) -> None:
    with _LOCK:
        items = _read_incidents()
        for i, it in enumerate(items):
            if it["id"] == incident.id:
                items[i] = incident.model_dump()
                break
        else:
            items.append(incident.model_dump())
        _write_incidents(items)


# ---------------------------------------------------------------------------
# Incident endpoints
# ---------------------------------------------------------------------------
@app.post("/api/incidents", response_model=Incident)
def create_incident(payload: IncidentCreate):
    incident = Incident(
        id=new_id("inc"),
        created_at=datetime.now(timezone.utc).isoformat(),
        **payload.model_dump(),
    )
    _save_incident(incident)
    return incident


@app.get("/api/incidents", response_model=List[Incident])
def list_incidents():
    items = _read_incidents()
    items.sort(key=lambda x: x["created_at"], reverse=True)
    return [Incident(**it) for it in items]


@app.get("/api/incidents/{incident_id}", response_model=Incident)
def get_incident(incident_id: str):
    return _get_incident_or_404(incident_id)


@app.post("/api/incidents/{incident_id}/analyze", response_model=AnalyzeResponse)
def analyze_incident(incident_id: str):
    incident = _get_incident_or_404(incident_id)
    result = agent.analyze_incident(incident)
    return AnalyzeResponse(incident=incident, **result)


@app.post("/api/incidents/{incident_id}/resolve", response_model=Incident)
def resolve_incident(incident_id: str, payload: ResolveIncident):
    incident = _get_incident_or_404(incident_id)
    incident.root_cause = payload.root_cause
    incident.solution = payload.solution
    incident.lessons_learned = payload.lessons_learned or ""
    incident.status = payload.resolution_status
    incident.resolved_at = datetime.now(timezone.utc).isoformat()
    _save_incident(incident)

    # Retain into Hindsight memory (the "learning" step)
    agent.learn_from_resolution(incident)
    return incident


# ---------------------------------------------------------------------------
# Memory (Hindsight) endpoints
# ---------------------------------------------------------------------------
@app.get("/api/memory")
def list_memory():
    return hindsight_memory.all_records()


@app.get("/api/memory/stats")
def memory_stats():
    return hindsight_memory.stats()


@app.post("/api/memory/seed")
def seed_memory():
    """Load bundled sample incidents (data/sample_incidents.json) into memory."""
    sample_path = os.path.join(DATA_DIR, "sample_incidents.json")
    if not os.path.exists(sample_path):
        raise HTTPException(status_code=404, detail="sample_incidents.json not found")
    with open(sample_path, "r") as f:
        samples = json.load(f)

    created = []
    for s in samples:
        rec = hindsight_memory.retain(
            incident_id=new_id("inc"),
            title=s["title"],
            error_message=s["error_message"],
            service=s["service"],
            severity=s.get("severity", "medium"),
            environment=s.get("environment", "production"),
            root_cause=s["root_cause"],
            solution=s["solution"],
            lessons_learned=s.get("lessons_learned", ""),
            outcome=s.get("outcome", "resolved"),
        )
        created.append(rec)
    return {"seeded": len(created), "records": created}


@app.post("/api/memory/reset")
def reset_all():
    hindsight_memory.reset()
    with _LOCK:
        _write_incidents([])
    return {"status": "reset"}


# ---------------------------------------------------------------------------
# Frontend static files
# ---------------------------------------------------------------------------
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
