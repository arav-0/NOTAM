"""Zero-setup local launcher for NOTAM Intelligence Dashboard (http://127.0.0.1:8000)."""

from __future__ import annotations

import asyncio
import os
import sys
import threading
import time
import warnings
import webbrowser
from pathlib import Path

# Always run from backend/ so SQLite DB, .env, and datasets resolve reliably on system restart
BACKEND_DIR = Path(__file__).resolve().parent
os.chdir(BACKEND_DIR)
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

if sys.platform == "win32":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uvicorn


def _open_browser(url: str) -> None:
    time.sleep(1.5)
    try:
        webbrowser.open(url)
    except Exception:
        pass


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    url = f"http://{host}:{port}"
    print(f"Starting NOTAM Intelligence Dashboard at {url}")
    print(f"API Documentation available at {url}/docs")
    if os.getenv("NO_BROWSER") != "1":
        threading.Thread(target=_open_browser, args=(url,), daemon=True).start()
    uvicorn.run("app.main:app", host=host, port=port, reload=False)
