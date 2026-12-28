#!/usr/bin/env python3
"""Cross-platform setup and launcher for GestureGrid.

Usage:
  python run.py setup                 create .venv, install deps, download model
  python run.py [PIN] [options]       run the app against http://192.168.4.1
  python run.py train [options]       run the guided trainer
  python run.py sim                   run the local fake ESP dashboard
  python run.py test [options]        run the unittest suite
"""

import os
import subprocess
import sys
import urllib.request
from pathlib import Path

from bootstrap import venv_python

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
MODEL = ROOT / "models" / "gesture_recognizer.task"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/latest/gesture_recognizer.task"
REQUIREMENTS = ROOT / "requirements.txt"

HELP = """GestureGrid launcher

  python run.py setup              Create .venv, install packages, download model
  python run.py [PIN] [options]    Run the app (default PIN 2468, ESP 192.168.4.1)
  python run.py train [options]    Run the guided trainer
  python run.py sim                Run the local dashboard at 127.0.0.1:8080
  python run.py test [options]     Run the unittest suite

Examples:
  python run.py 2468 --camera 1
  python run.py --esp 127.0.0.1:8080 --pin 2468
  python run.py train --files data/manual.jsonl data/snap/*.json

On Windows use "py run.py" or double-click run.bat.
On macOS/Linux you can also use "bash run.sh" with the same arguments.
"""


def _has_opt(args, name):
    return any(arg == name or arg.startswith(name + "=") for arg in args)


def app_args(argv):
    """Translate launcher arguments into main.py arguments."""
    args = list(argv)
    if args and not args[0].startswith("-"):
        pin = args.pop(0)
        return ["--esp", "192.168.4.1", "--pin", pin, *args]
    if _has_opt(args, "--esp"):
        return args
    if _has_opt(args, "--pin"):
        return ["--esp", "192.168.4.1", *args]
    return ["--esp", "192.168.4.1", "--pin", "2468", *args]


def find_venv_python():
    return venv_python(ROOT)


def ensure_venv():
    python = find_venv_python()
    if python.exists():
        return python
    print(f"Creating virtual environment in {VENV} ...")
    code = subprocess.call([sys.executable, "-m", "venv", str(VENV)])
    if code == 0 and python.exists():
        return python
    print(
        "Could not create .venv. On Debian/Ubuntu install python3-venv; "
        "on Windows reinstall Python with the 'venv' / pip option enabled."
    )
    return None


def deps_installed(python):
    code = subprocess.call(
        [str(python), "-c", "import cv2, mediapipe, numpy"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return code == 0


def ensure_deps(python):
    if deps_installed(python):
        return True
    print("Installing Python dependencies from requirements.txt ...")
    code = subprocess.call(
        [
            str(python),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-r",
            str(REQUIREMENTS),
        ]
    )
    if code != 0:
        print(
            "Dependency installation failed. Check your internet connection and Python version."
        )
        return False
    return True


def ensure_model():
    if MODEL.exists() and MODEL.stat().st_size > 0:
        return True
    print("Downloading the MediaPipe gesture model ...")
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    temp = MODEL.with_suffix(MODEL.suffix + ".part")
    try:
        urllib.request.urlretrieve(MODEL_URL, temp)
        os.replace(temp, MODEL)
    except Exception as error:
        try:
            temp.unlink()
        except OSError:
            pass
        print(f"Could not download the model: {error}")
        return False
    return True


def ensure_ready():
    python = ensure_venv()
    if python is None:
        return None
    if not ensure_deps(python):
        return None
    if not ensure_model():
        return None
    return python


def launch(script, args=(), python=None):
    python = python or find_venv_python()
    command = [str(python), str(ROOT / script), *map(str, args)]
    try:
        return subprocess.call(command, cwd=str(ROOT))
    except KeyboardInterrupt:
        return 130


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ("-h", "--help", "help"):
        print(HELP)
        return 0
    if args and args[0] == "setup":
        if ensure_ready() is None:
            return 1
        print("Setup done.")
        return 0
    if args and args[0] == "train":
        python = ensure_ready()
        return 1 if python is None else launch("train.py", args[1:], python)
    if args and args[0] == "test":
        python = ensure_venv()
        if python is None or not ensure_deps(python):
            return 1
        return subprocess.call(
            [
                str(python),
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests",
                "-t",
                ".",
                *args[1:],
            ],
            cwd=str(ROOT),
        )
    if args and args[0] == "sim":
        python = find_venv_python()
        if not python.exists():
            python = Path(sys.executable)
        return launch("sim_esp.py", args[1:], python)
    python = ensure_ready()
    if python is None:
        return 1
    return launch("main.py", app_args(args), python)


if __name__ == "__main__":
    raise SystemExit(main())
