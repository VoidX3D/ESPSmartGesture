# Changelog

All notable changes to GestureGrid are recorded here. This project follows a simple snapshot history rather than a strict semantic-release process.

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
