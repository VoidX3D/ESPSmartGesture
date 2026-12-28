"""GestureGrid. Gestures and outputs are set in config.json."""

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
import cli, ui
from devices.device import Board
from vision import brain as B, tolerance as T
from vision.camera import Camera
from vision.engine import Engine
from vision.recognizer import Recognizer
from vision.smooth import Smoother

CFG = json.loads((Path(__file__).parent / "config.json").read_text())
NAMES, ACTIONS = CFG["outputs"], CFG["actions"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--esp", help="normally 192.168.4.1; omit to simulate")
    ap.add_argument("--pin", default="2468")
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--mic", action="store_true", help="snaps also need the sound")
    args = ap.parse_args()
    cli.start_log(Path(__file__).resolve().parent / "data" / "log")
    cli.banner()
    manual = B.load_rows([B.DATA])
    if (
        manual
        and B.AUTO.exists()
        and (not B.MODEL.exists() or B.AUTO.stat().st_mtime > B.MODEL.stat().st_mtime)
    ):
        cli.status(
            "Training", True, B.train()
        )  # auto-train on top of your own examples
    brain, engine, recognizer = B.Brain(), Engine(ACTIONS), Recognizer(hands=1)
    cam, board, smooth = (
        Camera(args.camera),
        Board(args.esp, args.pin, len(NAMES)),
        Smoother(),
    )
    mic = None
    if args.mic:
        try:
            from vision.mic import Mic

            mic = Mic()
        except Exception as e:
            cli.status("Mic", False, str(e))
    cli.status(
        "Model",
        brain.w is not None,
        "custom model loaded" if brain.w else "rules only (run train.py)",
    )
    for gesture, (what, ch) in ACTIONS.items():
        cli.status(
            gesture,
            True,
            f"{what} {NAMES[ch] if what != 'all' else ('on' if ch else 'off')}",
        )
    ui.open_window("GestureGrid")
    seen, note, until, refresh, idle, error = 0, "", 0, 0, 0, ""
    try:
        while True:
            now = time.monotonic()
            if cam.frame is None or (cam.stamp == seen and now - cam.stamp < 1):
                time.sleep(0.005)
                continue
            seen = cam.stamp
            frame = cv2.flip(cam.frame, 1)
            hands = recognizer.read(frame)
            world, name, probs = None, None, {}
            if hands:
                world, name = recognizer.world[0], hands[0][0]
                brain.push(world, now)
                probs = brain.predict()
            events = engine.update(world, name, probs, now)
            for e in events:
                if e not in ACTIONS or (
                    e == "snap" and mic and abs(mic.click - now) > 0.45
                ):
                    continue
                what, ch = ACTIONS[e]
                board.do(what, ch)
                note, until = (
                    f"{e.upper()}  >  {what.upper()} {NAMES[ch] if what != 'all' else ''}",
                    now + 1.5,
                )
                cli.event(note)
                gesture = "pinch" if e.startswith("pinch") else e
                row = brain.example(gesture)
                if gesture in T.FILES and world is not None:
                    try:
                        T.save(
                            gesture,
                            world,
                            confidence=hands[0][1] if hands else None,
                            raw_label=hands[0][0] if hands else None,
                            example=row,
                        )
                    except OSError as err:
                        cli.event(f"DATA SAVE ERROR  {err}")
                if row and manual and not e.startswith("thumb"):
                    B.save(row, B.AUTO, keep=400)
            if manual and hands and not events and not engine.held and now - idle > 15:
                idle, row = now, brain.example("other")
                if row:
                    B.save(row, B.AUTO, keep=400)
            for gesture, (what, ch) in ACTIONS.items():  # held gestures
                if what != "hold":
                    continue
                if gesture in engine.held and now - refresh > 0.6:
                    board.do("hold", ch)
                    refresh = now
                elif gesture not in engine.held and gesture in getattr(
                    main, "was", set()
                ):
                    board.do("release", ch)
            main.was = set(engine.held)
            if hands:
                ui.draw_hand(frame, smooth(hands[0][2]))
            else:
                smooth.p = None
            if board.error != error:
                error = board.error
                cli.event(error or "ESP CONNECTED")
            view = ui.fit(frame, "GestureGrid")
            state = "   ".join(
                f"{n} {'ON' if s else 'off'}" for n, s in zip(NAMES, board.states)
            )
            ui.chip(view, board.error or state, "tl", ui.AMBER)
            ui.chip(view, f"{cam.fps:.0f} FPS", "tr", ui.MUTED, 0.5)
            if now < until:
                status, color = note, ui.MINT
            elif hands:
                status = f"TRACKING   HAND DETECTED   {hands[0][1]:.0%}"
                color = ui.MINT
            else:
                status, color = "NO HAND   PUT YOUR HAND IN VIEW", ui.AMBER
            ui.chip(view, status, "bl", color)
            ui.chip(view, "C camera   X wrong   Q quit", "br", ui.MUTED, 0.45)
            key = ui.show("GestureGrid", view)
            if key is None:
                break
            if key == ord("c"):
                cam.wanted = True
            elif key == ord("x"):
                B.undo(B.AUTO)
                note, until = "REMOVED LAST LEARNED EXAMPLE", now + 1.5
    finally:
        cam.close()
        recognizer.close()
        if mic:
            mic.close()
        cv2.destroyAllWindows()
        cli.close_log()


if __name__ == "__main__":
    main()
