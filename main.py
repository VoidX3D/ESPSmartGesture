"""GestureGrid. Gestures and outputs are set in config.json."""

import argparse
import json
import time
from pathlib import Path

from bootstrap import ensure_runtime

ensure_runtime(__file__)

import cv2
import cli
import ui
from devices.device import Board
from vision import brain as B, tolerance as T
from vision.camera import Camera
from vision.engine import Engine
from vision.recognizer import Recognizer
from vision.smooth import Smoother

ROOT = Path(__file__).resolve().parent
VALID_ACTIONS = ("toggle", "on", "off", "hold", "release", "all")


def load_config():
    """Read and validate config.json, raising a clean CliError on mistakes."""
    path = ROOT / "config.json"
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise cli.CliError(
            "config.json was not found.",
            f"Expected it at: {path}\nRestore the file from the repository.",
        ) from error
    except (OSError, json.JSONDecodeError) as error:
        raise cli.CliError(
            "Could not read config.json.",
            f"{type(error).__name__}: {error}",
        ) from error
    if not isinstance(cfg, dict):
        raise cli.CliError(
            "Invalid config.json.",
            "The top-level value must be a JSON object.",
        )
    outputs, actions = cfg.get("outputs"), cfg.get("actions")
    if (
        not isinstance(outputs, list)
        or not outputs
        or not all(isinstance(name, str) and name.strip() for name in outputs)
    ):
        raise cli.CliError(
            "Invalid config.json.",
            '"outputs" must be a non-empty list of output names.',
        )
    if not isinstance(actions, dict) or not actions:
        raise cli.CliError(
            "Invalid config.json.",
            '"actions" must map gestures to [action, channel] pairs.',
        )
    for gesture, rule in actions.items():
        if not (
            isinstance(rule, list)
            and len(rule) == 2
            and isinstance(rule[0], str)
            and isinstance(rule[1], int)
            and not isinstance(rule[1], bool)
        ):
            raise cli.CliError(
                "Invalid config.json.",
                f'Action for "{gesture}" must look like ["toggle", 0].',
            )
        what, channel = rule
        if what not in VALID_ACTIONS:
            raise cli.CliError(
                "Invalid config.json.",
                f'Unknown action "{what}" for "{gesture}". '
                f"Use one of: {', '.join(VALID_ACTIONS)}.",
            )
        if what == "all":
            if channel not in (0, 1):
                raise cli.CliError(
                    "Invalid config.json.",
                    f'"all" for "{gesture}" needs channel 0 (off) or 1 (on).',
                )
        elif not 0 <= channel < len(outputs):
            raise cli.CliError(
                "Invalid config.json.",
                f'Channel {channel} for "{gesture}" is out of range '
                f"(0-{len(outputs) - 1}).",
            )
    return outputs, actions


def parse_args(argv=None):
    ap = cli.CliParser(
        prog="GestureGrid",
        description="Control lights and outputs over Wi-Fi with hand gestures.",
        epilog="Start from the launcher with: python run.py 2468",
    )
    ap.add_argument(
        "--esp",
        metavar="HOST",
        help="ESP8266 address, e.g. 192.168.4.1; omit to simulate",
    )
    ap.add_argument(
        "--pin", default="2468", metavar="PIN", help="dashboard PIN (default: 2468)"
    )
    ap.add_argument(
        "--camera", type=int, default=0, metavar="N", help="camera index (default: 0)"
    )
    ap.add_argument(
        "--mic", action="store_true", help="require a microphone click for snaps"
    )
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    cli.start_log(ROOT / "data" / "log")
    cli.banner()
    names, actions = load_config()
    cam = recognizer = mic = None
    try:
        manual = B.load_rows([B.DATA])
        if (
            manual
            and B.AUTO.exists()
            and (
                not B.MODEL.exists() or B.AUTO.stat().st_mtime > B.MODEL.stat().st_mtime
            )
        ):
            try:  # auto-train on top of your own examples
                cli.status("Training", True, B.train())
            except Exception as error:
                cli.status("Training", False, f"skipped ({error})")
        brain, engine = B.Brain(), Engine(actions)
        cam = Camera(args.camera)
        board, smooth = Board(args.esp, args.pin, len(names)), Smoother()
        if args.mic:
            try:
                from vision.mic import Mic

                mic = Mic()
            except Exception as error:
                cli.status("Mic", False, str(error))
        recognizer = Recognizer(hands=1)
        cli.status(
            "Model",
            brain.w is not None,
            "custom model loaded" if brain.w else "rules only (run train.py)",
        )
        for gesture, (what, channel) in actions.items():
            cli.status(
                gesture,
                True,
                f"{what} {names[channel] if what != 'all' else ('on' if channel else 'off')}",
            )
        try:
            ui.open_window("GestureGrid")
        except cv2.error as error:
            raise cli.CliError(
                "Could not open the preview window.",
                f"{error}\nMake sure OpenCV has GUI support and a display is available.",
            ) from error
        seen, note, until, refresh, idle, error = 0, "", 0, 0, 0, ""
        while True:
            now = time.monotonic()
            if cam.frame is None or (cam.stamp == seen and now - cam.stamp < 1):
                time.sleep(0.005)
                continue
            seen = cam.stamp
            frame = cv2.flip(cam.frame, 1)
            try:
                hands = recognizer.read(frame)
            except Exception as err:
                raise cli.CliError(
                    "Hand tracking stopped unexpectedly.",
                    f"{type(err).__name__}: {err}\n"
                    "Restart the app; if it keeps happening, use GESTUREGRID_DEBUG=1.",
                ) from err
            world, name, probs = None, None, {}
            if hands:
                world, name = recognizer.world[0], hands[0][0]
                brain.push(world, now)
                probs = brain.predict()
            events = engine.update(world, name, probs, now)
            for e in events:
                if e not in actions or (
                    e == "snap" and mic and abs(mic.click - now) > 0.45
                ):
                    continue
                what, channel = actions[e]
                board.do(what, channel)
                note, until = (
                    f"{e.upper()}  >  {what.upper()} {names[channel] if what != 'all' else ''}",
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
                    try:
                        B.save(row, B.AUTO, keep=400)
                    except OSError as err:
                        cli.event(f"DATA SAVE ERROR  {err}")
            if manual and hands and not events and not engine.held and now - idle > 15:
                idle, row = now, brain.example("other")
                if row:
                    try:
                        B.save(row, B.AUTO, keep=400)
                    except OSError as err:
                        cli.event(f"DATA SAVE ERROR  {err}")
            for gesture, (what, channel) in actions.items():  # held gestures
                if what != "hold":
                    continue
                if gesture in engine.held and now - refresh > 0.6:
                    board.do("hold", channel)
                    refresh = now
                elif gesture not in engine.held and gesture in getattr(
                    main, "was", set()
                ):
                    board.do("release", channel)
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
                f"{n} {'ON' if s else 'off'}" for n, s in zip(names, board.states)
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
                try:
                    B.undo(B.AUTO)
                except OSError as err:
                    cli.event(f"UNDO FAILED  {err}")
                note, until = "REMOVED LAST LEARNED EXAMPLE", now + 1.5
    finally:
        if cam is not None:
            cam.close()
        if recognizer is not None:
            recognizer.close()
        if mic is not None:
            mic.close()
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
    finally:
        cli.close_log()
    return code


if __name__ == "__main__":
    raise SystemExit(entry())
