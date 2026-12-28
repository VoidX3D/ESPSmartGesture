"""Guided trainer. SPACE save what you just did, N next gesture, U undo, T train, Q quit.
Train from several data files: python3 train.py --files a.jsonl b.jsonl"""

import argparse, json, os, sys, time
from pathlib import Path

# If started with the system Python, switch to the project's virtual environment.
_venv_python = Path(__file__).resolve().parent / ".venv/bin/python"
if _venv_python.exists() and not os.environ.get("GESTUREGRID_VENV"):
    try:
        import cv2  # noqa: F401
    except ModuleNotFoundError:
        os.environ["GESTUREGRID_VENV"] = "1"
        os.execv(
            str(_venv_python),
            [str(_venv_python), str(Path(__file__).resolve()), *sys.argv[1:]],
        )

import cv2
import ui
from vision import brain as B
from vision.camera import Camera
from vision.recognizer import Recognizer
from vision.smooth import Smoother

ap = argparse.ArgumentParser()
ap.add_argument("--camera", type=int, default=0)
ap.add_argument("--files", nargs="+")
args = ap.parse_args()
if args.files:
    raise SystemExit(B.train(args.files))
actions = json.loads((Path(__file__).resolve().parent / "config.json").read_text())[
    "actions"
]
labels = ["other"] + sorted(
    {
        "pinch" if a.startswith("pinch") else a
        for a in actions
        if not a.startswith("thumb")
    }
)


def read_counts():
    rows = B.load_rows([B.DATA])
    return {name: sum(r["y"] == name for r in rows) for name in labels}


cam, rec, brain = Camera(args.camera), Recognizer(hands=1), B.Brain()
counts = read_counts()
i, note, note_until = 0, "", 0
smoother = Smoother()
ui.open_window("Trainer")
while True:
    now = time.monotonic()
    if note and now > note_until:
        note = ""
    if cam.frame is None:
        time.sleep(0.01)
        continue
    frame = cv2.flip(cam.frame, 1)
    hands = rec.read(frame)
    if hands:
        brain.push(rec.world[0], now)
        ui.draw_hand(frame, smoother(hands[0][2]))
    else:
        smoother.p = None
        brain.buffer.clear()
    count = counts.get(labels[i], 0)
    view = ui.fit(frame, "Trainer")
    ui.chip(
        view,
        f"TEACH: {labels[i].upper()}   {count}/30 saved",
        "tl",
        ui.AMBER,
        0.6,
    )
    if hands:
        tracking = (
            f"TRACKING   {hands[0][0].replace('_', ' ').upper()}   {hands[0][1]:.0%}"
        )
        ui.chip(view, tracking, "tr", ui.MINT, 0.55)
    else:
        ui.chip(view, "NO HAND   PUT YOUR HAND IN VIEW", "tr", ui.AMBER, 0.55)
    if note:
        bottom, bottom_color = note, ui.AMBER
    elif not hands:
        bottom, bottom_color = "raise your hand into the camera", ui.AMBER
    elif brain.ready():
        bottom, bottom_color = "READY  -  press SPACE to save", ui.MINT
    else:
        bottom, bottom_color = "keep your hand in view for 0.8s", ui.MINT
    ui.chip(view, bottom, "bl", bottom_color)
    ui.chip(view, "SPACE save  N next  U undo  T train  Q quit", "br", ui.MUTED, 0.5)
    key = ui.show("Trainer", view)
    if key is None:
        break
    if key == 32:
        row = brain.example(labels[i])
        if row:
            B.save(row, B.DATA)
            brain.buffer.clear()
            counts = read_counts()
            note, note_until = (
                f"SAVED {labels[i].upper()}  ({counts.get(labels[i], 0)}/30)",
                now + 1.5,
            )
        else:
            note, note_until = "KEEP HAND IN VIEW 0.8s, THEN SPACE", now + 2
    elif key == ord("n"):
        i, note, note_until = (i + 1) % len(labels), "", 0
    elif key == ord("u"):
        B.undo(B.DATA)
        counts = read_counts()
        note, note_until = "REMOVED LAST EXAMPLE", now + 1.5
    elif key == ord("t"):
        result = B.train()
        print(result)
        brain.load()
        if result.startswith("Need"):
            other = counts.get("other", 0)
            best = max((counts.get(k, 0) for k in labels if k != "other"), default=0)
            result = f"NEED 15+ OTHER ({other}) AND 15+ ONE GESTURE (BEST {best})"
        note, note_until = result, now + 4
cam.close()
rec.close()
cv2.destroyAllWindows()
