from pathlib import Path
import os
import tempfile


API_TOKEN = os.getenv("API_TOKEN", "local-dev-token")
DB_PATH = Path(os.getenv("DB_PATH", "templates.db"))

_SHM_PATH = Path("/dev/shm")
WORKSPACE_BASE = _SHM_PATH if _SHM_PATH.exists() else Path(tempfile.gettempdir())

ALLOWED_FORMATS = {"pdf", "svg", "png"}

