# NOTAM Intelligence

**Context-Aware NOTAM Intelligence and Flight Operational Impact Analysis System**

A hybrid AI + deterministic aviation intelligence platform that parses ICAO NOTAMs, evaluates 3D + temporal flight route intersections, performs semantic deduplication without discarding source records, detects cross-NOTAM operational conflicts, produces explainable risk rankings, and monitors active flights continuously.

## Architecture

- **Engine A — Parser & Decoder (`backend/app/engines/parser.py`)**: Extracts NOTAM headers (`N`/`R`/`C`), Q-line metadata/coordinates/radius, `A`–`G` fields, Q-code meanings, and grounded plain-English explanations.
- **Engine B — Geodesic Route Engine (`backend/app/engines/route_engine.py`)**: Resolves airports/waypoints, builds climb–cruise–descent altitude and UTC passage profiles, and runs independent Spatial, Vertical (reference-aware AGL/AMSL/FL), and Temporal intersection tests.
- **Engine C — Intelligent Deduplication (`backend/app/engines/dedup_engine.py`)**: Two-stage rule matching + 384-d cosine semantic similarity + `NOTAMR`/`NOTAMC` lifecycle linking while preserving every original notice.
- **Engine D — Conflict Detection (`backend/app/engines/conflict_engine.py`)**: Compares structured facility/state/validity events to surface contradictory NOTAMs while applying aviation schedule/traffic exceptions.
- **Engine E — Operational Relevance Ranking (`backend/app/engines/risk_engine.py`)**: Weighted $R = 0.35S + 0.25T + 0.20V + 0.20O$ scoring with hard-alert terminal overrides and evidence-backed explanations.
- **Monitoring Engine (`backend/app/engines/monitor_engine.py`)**: Re-analyses monitored flights upon new/replaced/cancelled NOTAMs and streams alerts over WebSockets (`/ws/alerts`).

## Quick Start (Zero-Setup Local Mode — Python Only)

```powershell
cd C:\Users\Arav\.gemini\antigravity\scratch\notam-intelligence\backend
python -m uvicorn app.main:app --reload --port 8000
```

Then open:
- **6-Page Interactive Dashboard**: `http://localhost:8000/`
- **Interactive FastAPI Docs**: `http://localhost:8000/docs`

Click **Load Delhi–Mumbai Demo (AI202)** in the top-right corner to load sample Indian NOTAMs, run route analysis, deduplication, conflict detection, and live monitoring simulation.

## Full Stack (Docker Compose: PostgreSQL + PostGIS + pgvector + Redis + Celery + React)

```bash
docker compose up --build
```

- React + Vite Frontend: `http://localhost:5173`
- FastAPI Backend: `http://localhost:8000`
- PostgreSQL + PostGIS + pgvector: `localhost:5432` (initialized from `db/init.sql`)

## Running Tests & 330-NOTAM Evaluation

```powershell
cd C:\Users\Arav\.gemini\antigravity\scratch\notam-intelligence\backend
python -m pytest -v
```
