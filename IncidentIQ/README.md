# IncidentIQ

An AI incident-response agent with persistent memory. It doesn't just answer
incidents — it remembers root causes, fixes, and outcomes from every past
incident, and recalls them when something similar happens again.

> "Every incident teaches IncidentIQ something, so the next similar incident
> can be solved using what it learned before."

## What's here

A working full-stack prototype:

- **Backend** — FastAPI (Python), with a clean `retain` / `recall` memory
  interface (`backend/hindsight_memory.py`) that currently uses a **mock**
  memory layer (keyword/term-overlap scoring, persisted to a local JSON
  file) so the app is fully runnable without external credentials.
- **Frontend** — a plain HTML/CSS/JS dashboard (no build step) that reports
  incidents, shows the AI analysis with a side-by-side **"Without Hindsight"
  vs "With Hindsight"** comparison, and a Memory tab showing everything the
  agent has learned.

The mock memory layer is isolated behind one file. Swapping in the real
Hindsight SDK/API later means only changing `backend/hindsight_memory.py` —
nothing else in the app needs to know the difference.

## Run it

```bash
cd IncidentIQ
pip install -r requirements.txt
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Then open **http://localhost:8000**.

## Demo flow (what to show judges)

1. Click **"Seed demo memory"** (top right) — loads 6 realistic resolved
   incidents into memory (payment API, orders, auth, database, etc.).
2. Go to **Report**, submit a *new* incident that's similar to one already
   in memory — e.g.:
   - Title: `Payment API database connection failure`
   - Error message: `psycopg2.OperationalError: connection pool exhausted`
   - Service: `Payment API`
3. Watch the **Analysis** panel: left side shows generic "without memory"
   triage; right side shows the matched past incident, its root cause, its
   fix, and a match score — this is the "before vs after Hindsight" story.
4. Click **"Mark resolved & teach IncidentIQ"**, fill in root cause /
   solution / lessons learned, and submit — this is the **Retain** step.
5. Go to the **Memory** tab to see it stored permanently, and the stats
   strip update (`Incidents learned`, `Successful solutions`, etc.).
6. Click **"Reset"** any time to wipe everything and start the story over
   from an empty memory.

## Project structure

```
IncidentIQ/
├── backend/
│   ├── main.py               # FastAPI app + routes, serves the frontend
│   ├── agent.py               # orchestrates analyzer + memory into a recommendation
│   ├── hindsight_memory.py    # MOCK Hindsight memory layer (retain / recall)
│   ├── incident_analyzer.py   # rule-based "generic" analysis (the no-memory baseline)
│   └── models.py              # Pydantic models
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
├── data/
│   └── sample_incidents.json  # seed data for the demo
├── requirements.txt
└── README.md
```

## API reference

| Method | Path                              | Description                              |
|--------|------------------------------------|-------------------------------------------|
| POST   | `/api/incidents`                  | create an incident                        |
| GET    | `/api/incidents`                  | list all incidents                        |
| GET    | `/api/incidents/{id}`             | get one incident                          |
| POST   | `/api/incidents/{id}/analyze`     | run analysis + Hindsight recall           |
| POST   | `/api/incidents/{id}/resolve`     | resolve incident + retain to Hindsight    |
| GET    | `/api/memory`                     | list all Hindsight memory records         |
| GET    | `/api/memory/stats`               | dashboard stats                           |
| POST   | `/api/memory/seed`                | load sample incidents into memory         |
| POST   | `/api/memory/reset`               | wipe all incidents + memory               |

## Wiring in the real Hindsight

`backend/hindsight_memory.py` exposes exactly four functions:
`retain(...)`, `recall(...)`, `all_records()`, `stats()`. Replace the JSON-file
implementation with real Hindsight SDK/API calls, keep the same function
signatures and return types (`MemoryRecord`, `RecallResult` from
`models.py`), and the rest of the app — agent, routes, frontend — works
unchanged.

## Notes

- Data persists to `data/hindsight_store.json` (memory) and
  `data/incidents_store.json` (incidents) between restarts.
- No API keys required to run this prototype — the "AI Agent" step
  currently uses rule-based analysis (`incident_analyzer.py`) rather than
  a live LLM call, so it's easy to demo offline. Swapping in a real LLM
  call is a small change to `agent.py`.
