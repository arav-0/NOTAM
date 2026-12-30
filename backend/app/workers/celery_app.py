"""Celery + Beat worker definitions for scheduled NOTAM polling (Docker/Redis production mode)."""

from __future__ import annotations

import os

try:
    from celery import Celery
except ImportError:  # Allow running zero-setup mode without Celery installed
    Celery = None

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")

if Celery is not None:
    celery_app = Celery(
        "notam_intelligence",
        broker=CELERY_BROKER_URL,
        backend=CELERY_RESULT_BACKEND,
    )
    celery_app.conf.beat_schedule = {
        "poll-authorized-notam-sources": {
            "task": "app.workers.celery_app.poll_sources_task",
            "schedule": 60.0,
        }
    }

    @celery_app.task(name="app.workers.celery_app.poll_sources_task")
    def poll_sources_task() -> dict[str, int]:
        from app.database import SessionLocal
        from app.engines.monitor_engine import reanalyze_monitored_flights

        db = SessionLocal()
        try:
            alerts = reanalyze_monitored_flights(db, trigger_notam=None, change_kind="POLL")
            return {"alerts_generated": len(alerts)}
        finally:
            db.close()
else:
    celery_app = None
