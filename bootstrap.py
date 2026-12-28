"""Switch to the project's virtual environment when needed."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path


def venv_python(root, windows=None):
    """Return the virtual environment's Python path for this OS."""
    if windows is None:
        windows = os.name == "nt"
    root = Path(root)
    return root / ".venv" / ("Scripts/python.exe" if windows else "bin/python")


def runtime_available():
    return (
        importlib.util.find_spec("cv2") is not None
        and importlib.util.find_spec("mediapipe") is not None
    )


def ensure_runtime(entry_file):
    """Re-run the entry script with .venv's Python if dependencies are missing."""
    if os.environ.get("GESTUREGRID_VENV") or runtime_available():
        return
    script = Path(entry_file).resolve()
    python = venv_python(script.parent)
    if not python.exists():
        return
    env = os.environ.copy()
    env["GESTUREGRID_VENV"] = "1"
    raise SystemExit(
        subprocess.call([str(python), str(script), *sys.argv[1:]], env=env)
    )
