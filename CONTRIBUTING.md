# Contributing to GestureGrid

Thanks for taking the time to improve GestureGrid. Bug reports, hardware notes, rule tweaks, documentation fixes, and focused pull requests are all welcome.

## Before you start

- Search existing issues and pull requests so we do not duplicate work.
- For a small fix or docs change, open a pull request directly.
- For a larger feature, hardware change, or behaviour change, open an issue first so we can agree on the approach.
- Read [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and [SECURITY.md](SECURITY.md).

## Reporting bugs

Please include:

- Operating system, Python version, and camera model.
- ESP8266 board and firmware version, or say that you used `sim_esp.py`.
- The command you ran and what you expected to happen.
- What actually happened, including the full traceback or the relevant `data/log/run_XXX.log` lines.
- Whether the problem is in camera capture, gesture recognition, the dashboard, the firmware, or training.

Remove personal data before posting: logs, gesture records, Wi-Fi names/passwords, and PINs.

## Development setup

```bash
# From the project root
bash run.sh setup
```

This creates `.venv`, installs `requirements.txt`, and downloads `models/gesture_recognizer.task` if it is missing. The main app switches to `.venv/bin/python` automatically when started with a system Python that does not have OpenCV.

Useful commands:

```bash
# Run with simulated hardware
python3 main.py

# Run against the local fake ESP
python3 sim_esp.py
python3 main.py --esp 127.0.0.1:8080

# Guided trainer
python3 train.py

# Tests
.venv/bin/python -m unittest discover -s tests -t . -v

# Syntax check changed Python files
.venv/bin/python -m py_compile main.py train.py cli.py ui.py
```

For firmware changes, open `firmware/gesturegrid_esp/gesturegrid_esp.ino` in the Arduino IDE with the ESP8266 board package installed and select **NodeMCU 1.0 (ESP-12E Module)**. With Arduino CLI:

```bash
arduino-cli compile --fqbn esp8266:esp8266:nodemcuv2 firmware/gesturegrid_esp
```

Flash only to a board you own. Never run motor power through a GPIO pin.

## Code style

- Match the existing style in the file you are editing; keep functions small and names clear.
- Prefer the Python standard library plus the existing dependencies (`opencv-python`, `mediapipe`, `numpy`). Explain any new dependency in the pull request.
- Keep camera, gesture rules, training, device transport, and UI concerns in their existing modules:
  - `vision/` — camera, recognizer, rules, smoothing, training, tolerance data
  - `devices/` — ESP HTTP client and simulated board state
  - `ui.py`, `cli.py` — OpenCV window helpers and terminal output/logging
  - `web/`, `firmware/gesturegrid_esp/` — phone dashboard and firmware
- If you edit `web/dashboard.html`, update the embedded copy in `firmware/gesturegrid_esp/dashboard.h` too and keep the labels in sync with `config.json` where relevant.
- Update `README.md` and `CHANGELOG.md` when user-facing behaviour, setup steps, files, or gesture/action configuration changes.

## Tests and checks

- Run the full unittest suite before opening a pull request.
- Add or update tests when changing CLI logging, tolerance storage, gesture decoding, training helpers, or other testable logic.
- For camera/UI changes, describe the camera and lighting conditions you tested in the pull request.
- For firmware changes, include the Arduino CLI or IDE compile result and the board tested (if hardware was available).
- Keep `data/`, `.venv/`, caches, personal gesture samples, and generated logs out of commits unless a pull request is specifically providing a sanitized example dataset.

## Pull requests

1. Keep each pull request focused on one problem or feature.
2. Rebase or merge the latest `main` before requesting review if needed.
3. Explain what changed, why it changed, and how it was tested.
4. Include screenshots or a short log when changing the camera overlay, dashboard, or firmware API.
5. Be ready to adjust the change after review. Maintainers may ask for smaller commits or tests.

## Data and privacy

Gestures are processed locally. Tolerance and training files contain hand landmark measurements and feature windows, not photographs or video. Still, treat `data/` as personal data: do not post raw `data/snap/`, `data/peace/`, `data/pinch/`, `data/manual.jsonl`, `data/auto.jsonl`, or logs without reviewing and sanitizing them.

## License

By contributing, you agree that your contributions are licensed under the MIT License in [LICENSE](LICENSE).
