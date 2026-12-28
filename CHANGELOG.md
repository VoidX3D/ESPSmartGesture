# Changelog

All notable changes to GestureGrid are recorded here. This project follows a simple snapshot history rather than a strict semantic-release process.

## [Unreleased]

### Added

- Cross-platform launcher `run.py` with `setup`, app launch with shorthand PIN, `train`, `sim`, and `test` commands; works with `python3 run.py` on macOS/Linux and `py run.py` on Windows.
- `run.bat` Windows launcher, `bootstrap.py` platform-aware virtual-environment handoff, and `.gitattributes` line-ending rules.
- Cross-platform camera backend selection: V4L2 on Linux, DirectShow/MSMF on Windows, and AVFoundation on macOS, with Windows/macOS camera-index handling.
- Windows console ANSI colour support and UTF-8 terminal/file encoding, plus guarded OpenCV window flags with a fallback.
- Platform tests for launcher arguments, virtual-environment paths, and camera backend/device selection.
- Clean CLI error output (`✖` message plus hint), written to the run log, for bad arguments, camera/model failures, invalid config or training files, failed setup/downloads, and a busy simulator port.
- `GESTUREGRID_DEBUG=1` opt-in for native MediaPipe/OpenCV/Qt logs and full tracebacks; test coverage in `tests/test_cli_errors.py` (38 tests total).

### Fixed

- Distant hands are now recognised more reliably: `vision/recognizer.py` retries a full-frame miss on the middle half of the frame (2× center zoom), stays in zoom mode while the hand is found, falls back to the full frame when it leaves, and maps landmarks back to full-frame coordinates.
- Pinch contact tolerances are relaxed slightly for smaller/farther hands, while still requiring two matching frames, an extended index, and hand reopening before the next pinch.
- Pinch detection is now debounced and fires on confirmed thumb–index contact instead of release. Open palms, fists, snap-like poses, and single-frame tracking glitches no longer trigger pinch, and the hand must reopen before another pinch can fire.
- `pinch2` double-pinch counting now confirms the second pinch on contact, while a single pinch still falls back to `pinch1` after the 0.6-second timeout.

### Changed

- `run.sh` is now a thin macOS/Linux wrapper around `run.py`; setup no longer requires `wget` or `v4l2-ctl`.
- Native MediaPipe, OpenCV, and Qt warnings are suppressed during normal startup so the terminal only shows GestureGrid status, events, and clean errors.
- `sim_esp.py` reports port conflicts without a traceback and rejects malformed API requests with HTTP 400.
- README, CONTRIBUTING, SECURITY, and learn guide now document Windows, macOS, and Linux setup and troubleshooting.

## [1.0.0] - 2026-12-28

### Added

- Fourth output channel on NodeMCU D6 for a red LED: a held thumbs-up turns it on and keeps it on, and a held thumbs-down turns it off and keeps it off. Dashboard and simulator updated to four channels.
- Per-run plain-text CLI logs in `data/log/run_001.log`, `run_002.log`, and so on, including the startup banner, status lines, and timestamped gesture events.
- Unit tests for CLI log numbering and plain-text output.
- Project documentation: expanded README, MIT `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, and this changelog.
- Simple presentation guide in `learn.md` with diagrams, gesture timelines, wiring figure, glossary, demo script, and teacher Q&A.

### Changed

- Verified gesture tolerances now rotate into numbered files such as `data/peace/peace_001.json` with at most 100 entries per file.
- Refreshed `wiring.png` for the three-LED setup (D1, D2, D6), the open D5 motor placeholder, and an optional future motor-stage schematic with transistor, flyback diode, and separate supply.
- Removed the old version label from the title, docs, and wiring diagram; the project is now presented as GestureGrid with an optional motor output.
- Clarified that the motor stage is optional and D5 stays open until the transistor, flyback diode, and motor supply are added.

## [0.1.0] - 2026-12-28

### Added

- Verification-time tolerance capture for confirmed `snap`, `peace`, and `pinch` actions, including rule measurements, confidence, raw MediaPipe label, and trainer-compatible feature windows.
- Chunked JSON tolerance storage and support for loading JSON or JSONL training rows.
- Guided trainer, auto-training from manual plus auto-collected examples, custom pose model, and dataset training from `--files`.
- Phone dashboard, ESP8266 AP firmware, local `sim_esp.py` simulator, threaded V4L2 camera capture, gesture rule engine, hand landmarks overlay, and run log directory.
- Git snapshot baseline for the rewritten GestureGrid project.

### Fixed

- OpenCV window close handling no longer raises on shutdown.
- Snap detection arms on the first contact frame and tolerates brief missing-hand frames.
