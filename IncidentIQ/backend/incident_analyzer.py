"""
incident_analyzer.py
---------------------
Lightweight rule-based classifier that gives generic possible causes
and investigation steps for an incident BEFORE we check memory.
This represents "what a normal AI chatbot would say" - i.e. the
"Without Hindsight" baseline shown in the dashboard.
"""
from __future__ import annotations

from typing import List, Tuple

_RULES: List[Tuple[List[str], List[str], List[str]]] = [
    (
        ["database", "db", "connection", "pool", "sql", "postgres", "mysql"],
        [
            "Database unavailable",
            "Network issue between app and database",
            "Connection timeout",
            "Connection pool exhaustion",
        ],
        [
            "Check database connectivity and logs",
            "Inspect current connection pool usage/limits",
            "Review recent deploys or config changes to the DB layer",
        ],
    ),
    (
        ["500", "http", "timeout", "api", "gateway", "endpoint"],
        [
            "Upstream dependency failure",
            "Request timeout",
            "Unhandled exception in request handler",
            "Rate limiting / throttling",
        ],
        [
            "Check API error logs and stack traces",
            "Check upstream/downstream service health",
            "Review recent deployments to this service",
        ],
    ),
    (
        ["cpu", "load", "throttl", "latency"],
        [
            "Inefficient or runaway process",
            "Traffic spike",
            "Insufficient compute resources",
            "Infinite loop / retry storm",
        ],
        [
            "Check CPU utilization graphs and top processes",
            "Check for traffic anomalies or bot activity",
            "Review autoscaling configuration",
        ],
    ),
    (
        ["memory", "oom", "heap", "leak"],
        [
            "Memory leak",
            "Insufficient memory allocation",
            "Unbounded cache growth",
        ],
        [
            "Check memory usage trend over time",
            "Capture and inspect a heap dump",
            "Review recent code changes for large in-memory buffers",
        ],
    ),
    (
        ["deploy", "deployment", "rollout", "config", "release"],
        [
            "Bad configuration change",
            "Failed migration",
            "Incompatible dependency version",
        ],
        [
            "Check deployment/CI logs for the failing step",
            "Diff the configuration against the last known-good release",
            "Consider rolling back to the previous version",
        ],
    ),
    (
        ["auth", "login", "token", "credential", "permission", "unauthorized"],
        [
            "Expired credentials or certificates",
            "Auth provider outage",
            "Misconfigured permissions/roles",
        ],
        [
            "Check auth provider status page",
            "Verify token/certificate expiration",
            "Review recent IAM/permission changes",
        ],
    ),
]

_DEFAULT_CAUSES = [
    "Unhandled edge case in application logic",
    "Third-party dependency issue",
    "Infrastructure or network anomaly",
]
_DEFAULT_STEPS = [
    "Check application and infrastructure logs around the incident time",
    "Check recent deploys, config changes, or feature flags",
    "Check dependency/service health dashboards",
]


def analyze(title: str, error_message: str) -> Tuple[List[str], List[str]]:
    text = f"{title} {error_message}".lower()
    for keywords, causes, steps in _RULES:
        if any(k in text for k in keywords):
            return causes, steps
    return _DEFAULT_CAUSES, _DEFAULT_STEPS
