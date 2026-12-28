"""Small trainable network that sits on top of the MediaPipe hand points."""

import json, math
from collections import deque
from pathlib import Path
import numpy as np

import cli

ROOT = Path(__file__).resolve().parents[1]
DATA, AUTO, MODEL = (
    ROOT / "data/manual.jsonl",
    ROOT / "data/auto.jsonl",
    ROOT / "models/custom.npz",
)
SPAN, STEPS = 0.8, 12
PAIRS = [(4, 12), (4, 8), (12, 2), (8, 0), (12, 0), (16, 0), (20, 0)]


def features(p):
    size = math.dist(p[0], p[9]) or 1
    return [round(math.dist(p[a], p[b]) / size, 3) for a, b in PAIRS]


def vector(t, f):
    grid = np.linspace(t[-1] - SPAN, t[-1], STEPS)
    return np.concatenate([np.interp(grid, t, c) for c in np.array(f).T])


def forward(w, x):
    h = np.tanh(x @ w["a"] + w["b"])
    z = h @ w["c"] + w["d"]
    z = np.exp(z - z.max(1, keepdims=True))
    return h, z / z.sum(1, keepdims=True)


def load_rows(paths):
    rows = []
    for p in paths:
        path = Path(p)
        if not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8").strip()
            if not text:
                continue
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                rows.extend(json.loads(l) for l in text.splitlines() if l.strip())
            else:
                rows.extend(data if isinstance(data, list) else [data])
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise cli.CliError(
                f"Could not read training data: {path.name}",
                f"{type(error).__name__}: {error}\n"
                f"Fix or remove the damaged file: {path}",
            ) from error
    return rows


def train(paths=(DATA, AUTO), model=MODEL):
    rows = load_rows(paths)
    names = sorted({r["y"] for r in rows})
    names = [n for n in names if sum(r["y"] == n for r in rows) >= 15]
    if "other" not in names or len(names) < 2:
        return "Need 15+ examples of 'other' and of at least one gesture."
    rows = [r for r in rows if r["y"] in names]
    rng = np.random.default_rng(1)
    test = set(rng.choice(len(rows), len(rows) // 5, replace=False).tolist())

    def fit(ids):
        x, y = [], []
        for i in ids:
            r = rows[i]
            for n in range(6):  # speed and noise variations
                v = vector(
                    np.array(r["t"]) * (rng.uniform(0.85, 1.15) if n else 1), r["f"]
                )
                x.append(v + (rng.normal(0, 0.03, v.shape) if n else 0))
                y.append(names.index(r["y"]))
        x, y, k = np.array(x), np.array(y), len(names)
        w = {
            "a": rng.normal(0, 0.1, (x.shape[1], 32)),
            "b": np.zeros(32),
            "c": rng.normal(0, 0.1, (32, k)),
            "d": np.zeros(k),
        }
        m, v = ({n: 0 * a for n, a in w.items()} for _ in range(2))
        weight = (len(y) / (k * np.bincount(y, minlength=k).clip(1)))[y][:, None]
        for s in range(1, 401):
            h, p = forward(w, x)
            e = (p - np.eye(k)[y]) * weight / len(x)
            eh = e @ w["c"].T * (1 - h * h)
            g = {"a": x.T @ eh, "b": eh.sum(0), "c": h.T @ e, "d": e.sum(0)}
            for n in w:
                gr = g[n] + 1e-3 * w[n]
                m[n] = 0.9 * m[n] + 0.1 * gr
                v[n] = 0.999 * v[n] + 0.001 * gr * gr
                w[n] -= (
                    0.01
                    * (m[n] / (1 - 0.9**s))
                    / (np.sqrt(v[n] / (1 - 0.999**s)) + 1e-8)
                )
        return w

    w = fit([i for i in range(len(rows)) if i not in test])
    hits = [
        names[forward(w, vector(rows[i]["t"], rows[i]["f"])[None])[1][0].argmax()]
        == rows[i]["y"]
        for i in test
    ]
    Path(model).parent.mkdir(exist_ok=True)
    np.savez(model, names=np.array(names), **fit(range(len(rows))))
    return (
        f"Trained {names} on {len(rows)} examples. Held-out score {np.mean(hits):.0%}"
    )


class Brain:
    def __init__(self, model=MODEL):
        self.model, self.buffer = model, deque()
        self.load()

    def load(self):
        if not Path(self.model).exists():
            self.w = None
            return
        try:
            self.w = dict(np.load(self.model))
        except Exception as error:
            raise cli.CliError(
                "Could not load the personal model.",
                f"{self.model} may be damaged: {type(error).__name__}: {error}\n"
                f"Delete that file and retrain with: python run.py train",
            ) from error

    def push(self, p, now):
        if self.buffer and now - self.buffer[-1][0] > 0.3:
            self.buffer.clear()
        self.buffer.append((now, features(p)))
        while now - self.buffer[0][0] > 1.2:
            self.buffer.popleft()

    def ready(self):
        return len(self.buffer) > 6 and self.buffer[-1][0] - self.buffer[0][0] >= SPAN

    def predict(self):
        if not (self.w and self.ready()):
            return {}
        t, f = zip(*self.buffer)
        return dict(
            zip(self.w["names"].tolist(), forward(self.w, vector(t, f)[None])[1][0])
        )

    def example(self, label):
        if not self.ready():
            return None
        t0 = self.buffer[0][0]
        return {
            "y": label,
            "t": [round(t - t0, 3) for t, _ in self.buffer],
            "f": [f for _, f in self.buffer],
        }


def save(row, path, keep=None):
    path.parent.mkdir(exist_ok=True)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    lines = (lines + [json.dumps(row)])[-(keep or 100000) :]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def undo(path):
    if path.exists():
        path.write_text(
            "".join(
                l + "\n" for l in path.read_text(encoding="utf-8").splitlines()[:-1]
            ),
            encoding="utf-8",
        )
