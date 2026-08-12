"""
hindsight_memory.py
--------------------
A MOCK implementation of a "Hindsight" persistent-memory layer.

This is intentionally isolated behind a small, clean interface
(`retain`, `recall`, `all_records`, `stats`) so that swapping this
mock for the real Hindsight SDK/API later only requires changing
this one file - nothing in agent.py, incident_analyzer.py, or main.py
needs to change.

Real Hindsight would likely offer something like:
    hindsight_client.memories.add(...)
    hindsight_client.memories.search(query=..., filters=...)

We emulate that shape here with:
    retain(record) -> stores a MemoryRecord permanently (JSON file)
    recall(query, service=None, top_k=3) -> semantic-ish search over
        stored records using keyword/term overlap scoring.

Storage is a local JSON file so memory persists across server restarts,
which mirrors Hindsight's "persistent memory" behavior for the demo.
"""
from __future__ import annotations

import json
import os
import re
import threading
from datetime import datetime, timezone
from typing import List, Optional

from models import MemoryRecord, RecallResult, new_id

_LOCK = threading.Lock()
_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
_STORE_PATH = os.path.join(_DATA_DIR, "hindsight_store.json")

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "to", "of",
    "in", "on", "for", "and", "or", "with", "at", "by", "from", "this",
    "that", "it", "its", "into", "as", "not", "no", "we", "our", "after",
    "error", "errors", "issue", "issues", "problem", "problems",
}


def _tokenize(text: str) -> List[str]:
    words = re.findall(r"[a-zA-Z0-9]+", (text or "").lower())
    return [w for w in words if w not in _STOPWORDS and len(w) > 2]


def _ensure_store() -> None:
    os.makedirs(_DATA_DIR, exist_ok=True)
    if not os.path.exists(_STORE_PATH):
        with open(_STORE_PATH, "w") as f:
            json.dump([], f)


def _read_all() -> List[dict]:
    _ensure_store()
    with open(_STORE_PATH, "r") as f:
        return json.load(f)


def _write_all(records: List[dict]) -> None:
    with open(_STORE_PATH, "w") as f:
        json.dump(records, f, indent=2)


def retain(
    incident_id: str,
    title: str,
    error_message: str,
    service: str,
    severity: str,
    environment: str,
    root_cause: str,
    solution: str,
    lessons_learned: str = "",
    outcome: str = "resolved",
) -> MemoryRecord:
    """Persist a resolved incident into long-term memory."""
    record = MemoryRecord(
        id=new_id("mem"),
        incident_id=incident_id,
        title=title,
        error_message=error_message,
        service=service,
        severity=severity,
        environment=environment,
        root_cause=root_cause,
        solution=solution,
        lessons_learned=lessons_learned,
        outcome=outcome,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    with _LOCK:
        records = _read_all()
        records.append(record.model_dump())
        _write_all(records)
    return record


def recall(
    query_title: str,
    query_error_message: str,
    service: Optional[str] = None,
    top_k: int = 3,
    min_score: float = 0.12,
) -> List[RecallResult]:
    """
    Search memory for incidents similar to the given query.

    Scoring (mock "semantic-ish" search):
      - Jaccard-style term overlap between combined query text and each
        memory's combined text (title + error_message + root_cause + solution)
      - +0.25 boost if `service` matches exactly
      - Returns results sorted by score desc, filtered by min_score
    """
    with _LOCK:
        records = _read_all()

    query_terms = set(_tokenize(f"{query_title} {query_error_message}"))
    if not query_terms:
        return []

    results: List[RecallResult] = []
    for r in records:
        mem_terms = set(
            _tokenize(f"{r['title']} {r['error_message']} {r['root_cause']} {r['solution']}")
        )
        if not mem_terms:
            continue
        overlap = query_terms & mem_terms
        union = query_terms | mem_terms
        jaccard = len(overlap) / len(union) if union else 0.0

        score = jaccard
        if service and r.get("service", "").lower() == service.lower():
            score += 0.25
        score = min(score, 1.0)

        if score >= min_score:
            results.append(
                RecallResult(
                    record=MemoryRecord(**r),
                    score=round(score, 3),
                    matched_terms=sorted(overlap)[:8],
                )
            )

    results.sort(key=lambda x: x.score, reverse=True)
    return results[:top_k]


def all_records() -> List[MemoryRecord]:
    with _LOCK:
        records = _read_all()
    return [MemoryRecord(**r) for r in records]


def stats() -> dict:
    records = all_records()
    services = sorted({r.service for r in records})
    # "repeated problems" = services/root-causes that appear more than once
    from collections import Counter

    cause_counts = Counter(r.root_cause.strip().lower() for r in records)
    repeated = sum(1 for _, c in cause_counts.items() if c > 1)

    return {
        "total_incidents_learned": len(records),
        "successful_solutions": sum(1 for r in records if r.outcome == "resolved"),
        "repeated_problems": repeated,
        "services": services,
    }


def reset() -> None:
    """Clear all memory (useful for demo resets)."""
    with _LOCK:
        _write_all([])
