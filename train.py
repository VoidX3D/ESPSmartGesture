"""Guided trainer. SPACE save what you just did, N next gesture, U undo, T train, Q quit.
Train from several data files: python run.py train --files a.jsonl b.jsonl
"""

import argparse
import json
import time
from pathlib import Path

from bootstrap import ensure_runtime

ensure_runtime(__file__)

import cv2
import cli
import ui
from vision import brain as B
from vision.camera import Camera
from vision.recognizer import Recognizer
from vision.smooth import Smoother

ROOT = Path(__file__).resolve().parent


def parse_args(argv=None):
    ap = cli.CliParser(
        prog="GestureGrid Trainer",
        description="Teach custom hand poses and train the personal model.",
        epilog="Examples:\n  python run.py train\n"
        "  python run.py train --files data/manual.jsonl data/snap/*.json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--camera", type=int, default=0, metavar="N", help="camera index (default: 0)"
    )
    ap.add_argument(
        "--files",
        nargs="+",
        metavar="FILE",
        help="train immediately from saved training or tolerance files",
    )
    return ap.parse_args(argv)


def load_actions():
    path = ROOT / "config.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))["actions"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise cli.CliError(
            "Could not read config.json.",
            f"{type(error).__name__}: {error}\n"
            f"Check that {path} exists and contains valid JSON with an 'actions' object.",
        ) from error


def train_files(paths):
    missing = [path for path in map(Path, paths) if not path.exists()]
    if missing:
        raise cli.CliError(
            f"Training file not found: {missing[0]}",
            "Check the path, or collect examples first with: python run.py train",
        )
    try:
        result = B.train(paths)
    except cli.CliError:
        raise
    except Exception as error:
        raise cli.CliError(
            "Could not train from those files.",
            f"{type(error).__name__}: {error}\n"
            "Check that each file is valid training JSON.",
        ) from error
    print(result)
    return 0 if not result.startswith("Need") else 1


def read_counts(labels):
    rows = B.load_rows([B.DATA])
    return {name: sum(r["y"] == name for r in rows) for name in labels}


def main(argv=None):
    args = parse_args(argv)
    if args.files:
        return train_files(args.files)
    actions = load_actions()
    labels = ["other"] + sorted(
        {
            "pinch" if a.startswith("pinch") else a
            for a in actions
            if not a.startswith("thumb")
        }
    )
    cam = rec = None
    try:
        cam, rec, brain = Camera(args.camera), Recognizer(hands=1), B.Brain()
        counts = read_counts(labels)
        i, note, note_until = 0, "", 0
        smoother = Smoother()
        try:
            ui.open_window("Trainer")
        except cv2.error as error:
            raise cli.CliError(
                "Could not open the trainer window.",
                f"{error}\nMake sure OpenCV has GUI support and a display is available.",
            ) from error
        while True:
            now = time.monotonic()
            if note and now > note_until:
                note = ""
            if cam.frame is None:
                time.sleep(0.01)
                continue
            frame = cv2.flip(cam.frame, 1)
            try:
                hands = rec.read(frame)
            except Exception as error:
                raise cli.CliError(
                    "Hand tracking stopped unexpectedly.",
                    f"{type(error).__name__}: {error}\n"
                    "Restart the trainer; if it keeps happening, use GESTUREGRID_DEBUG=1.",
                ) from error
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
                tracking = f"TRACKING   {hands[0][0].replace('_', ' ').upper()}   {hands[0][1]:.0%}"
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
            ui.chip(
                view, "SPACE save  N next  U undo  T train  Q quit", "br", ui.MUTED, 0.5
            )
            key = ui.show("Trainer", view)
            if key is None:
                break
            if key == 32:
                row = brain.example(labels[i])
                if row:
                    try:
                        B.save(row, B.DATA)
                    except OSError as error:
                        note, note_until = f"SAVE FAILED  {error}", now + 2.5
                    else:
                        brain.buffer.clear()
                        counts = read_counts(labels)
                        note, note_until = (
                            f"SAVED {labels[i].upper()}  ({counts.get(labels[i], 0)}/30)",
                            now + 1.5,
                        )
                else:
                    note, note_until = "KEEP HAND IN VIEW 0.8s, THEN SPACE", now + 2
            elif key == ord("n"):
                i, note, note_until = (i + 1) % len(labels), "", 0
            elif key == ord("u"):
                try:
                    B.undo(B.DATA)
                except OSError as error:
                    note, note_until = f"UNDO FAILED  {error}", now + 2.5
                else:
                    counts = read_counts(labels)
                    note, note_until = "REMOVED LAST EXAMPLE", now + 1.5
            elif key == ord("t"):
                try:
                    result = B.train()
                    brain.load()
                except cli.CliError as error:
                    result = f"TRAINING FAILED  {error.message}"
                except Exception as error:
                    result = f"TRAINING FAILED  {type(error).__name__}: {error}"
                else:
                    print(result)
                if result.startswith("Need"):
                    other = counts.get("other", 0)
                    best = max(
                        (counts.get(k, 0) for k in labels if k != "other"), default=0
                    )
                    result = (
                        f"NEED 15+ OTHER ({other}) AND 15+ ONE GESTURE (BEST {best})"
                    )
                note, note_until = result, now + 4
    finally:
        if rec is not None:
            rec.close()
        if cam is not None:
            cam.close()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


def entry(argv=None):
    try:
        code = main(argv) or 0
    except cli.CliError as error:
        cli.error(error.message, error.hint)
        code = error.code
    except KeyboardInterrupt:
        print("\n  Stopped.")
        code = 130
    except Exception as error:
        if cli.debug_enabled():
            raise
        cli.error(
            f"Unexpected error: {type(error).__name__}: {error}",
            "Run again with GESTUREGRID_DEBUG=1 to see the full traceback.",
        )
        code = 1
    return code


if __name__ == "__main__":
    raise SystemExit(entry())
