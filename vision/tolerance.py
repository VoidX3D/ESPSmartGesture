"""Save verified gesture tolerances for later model training."""

import json
import math
import os
import time
from pathlib import Path

from vision.brain import features

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data"
GESTURES = ("peace", "snap", "pinch")
FILES = set(GESTURES)
PER_FILE = 100


def measure(p):
    """Return the hand measurements used by the gesture rules."""
    size = math.dist(p[0], p[9]) or 1.0

    def norm(a, b):
        return round(math.dist(p[a], p[b]) / size, 4)

    def reach(tip):
        return round(math.dist(p[tip], p[0]) / (math.dist(p[tip - 2], p[0]) or 1), 4)

    return {
        "gap": norm(4, 12),
        "index": norm(4, 8),
        "land": norm(12, 2),
        "spread": norm(8, 12),
        "size": round(size, 5),
        "reach": {
            "index": reach(8),
            "middle": reach(12),
            "ring": reach(16),
            "pinky": reach(20),
        },
        "features": [round(x, 3) for x in features(p)],
    }


def record(
    gesture,
    points,
    confidence=None,
    raw_label=None,
    example=None,
    saved_at=None,
):
    """Build one verified-gesture record in a trainer-compatible format."""
    if gesture not in FILES:
        raise ValueError(f"Unknown gesture for tolerance data: {gesture}")
    row = {
        "y": gesture,
        "gesture": gesture,
        "saved_at": round(time.time() if saved_at is None else saved_at, 3),
        "tolerances": measure(points),
        "confidence": None if confidence is None else round(confidence, 4),
        "raw_label": raw_label,
    }
    if example:
        row["t"] = example["t"]
        row["f"] = example["f"]
    else:
        row["t"] = [0.0]
        row["f"] = [row["tolerances"]["features"]]
    return row


def _read(path):
    if not path.exists():
        return []
    try:
        old = json.loads(path.read_text(encoding="utf-8") or "[]")
    except (json.JSONDecodeError, OSError):
        path.replace(path.with_suffix(path.suffix + ".corrupt"))
        return []
    return old if isinstance(old, list) else [old]


def save(
    gesture,
    points,
    confidence=None,
    raw_label=None,
    example=None,
    folder=FOLDER,
):
    """Append to data/<gesture>/<gesture>_001.json, rotating every PER_FILE rows."""
    if gesture not in FILES:
        raise ValueError(f"Unknown gesture for tolerance data: {gesture}")
    root = Path(folder) / gesture
    root.mkdir(parents=True, exist_ok=True)
    indexes = []
    for p in root.glob(f"{gesture}_*.json"):
        tail = p.stem[len(gesture) + 1 :]
        if tail.isdigit():
            indexes.append(int(tail))
    index = max(indexes) if indexes else 1
    path = root / f"{gesture}_{index:03d}.json"
    rows = _read(path)
    if len(rows) >= PER_FILE:
        index += 1
        path = root / f"{gesture}_{index:03d}.json"
        rows = []
    rows.append(record(gesture, points, confidence, raw_label, example))
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(rows, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)
    return path
