"""Pytest fixtures ensuring isolated test database execution and clean Windows event loop."""

import asyncio
import os
import sys
import tempfile
import warnings
from pathlib import Path

if sys.platform == "win32":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

_TMP_DB = Path(tempfile.gettempdir()) / "notam_intelligence_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
