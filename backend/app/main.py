"""FastAPI entry point serving APIs, WebSocket alerts, and the zero-setup web dashboard."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.routes import router as api_router
from app.config import settings
from app.database import init_db
from app.engines.monitor_engine import monitoring_manager, ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield
    monitoring_manager.stop_all()


app = FastAPI(
    title="NOTAM Intelligence API",
    description="Context-Aware NOTAM Intelligence and Flight Operational Impact Analysis System",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.websocket("/ws/alerts")
async def websocket_alerts(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


_WEB_INDEX = Path(__file__).resolve().parent / "web" / "index.html"


@app.get("/", include_in_schema=False)
def serve_builtin_dashboard():
    if _WEB_INDEX.exists():
        return FileResponse(_WEB_INDEX)
    return {
        "message": "NOTAM Intelligence API is running. Open /docs for interactive API documentation."
    }
