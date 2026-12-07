"""
Vercel Serverless Entrypoint for Aurelia FastAPI Application
"""

import os
import sys
import tempfile
from pathlib import Path

# Ensure project root is on sys.path before importing backend modules
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Ensure writable temp DB path on serverless filesystems (resolves to /tmp on Vercel Linux)
if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
    os.environ.setdefault("DB_PATH", str(Path(tempfile.gettempdir()) / "aurelia_data" / "finance_manager.db"))

from backend.main import app  # noqa: E402,F401
