# GestureGrid

![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-Gesture%20Recognizer-0097A7)
![OpenCV](https://img.shields.io/badge/OpenCV-camera%20pipeline-5C3EE8?logo=opencv&logoColor=white)
![ESP8266](https://img.shields.io/badge/ESP8266-NodeMCU-000000?logo=arduino&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green.svg)

GestureGrid is a local-first, gesture-controlled smart-light controller with an optional motor output. A webcam watches your hand with MediaPipe, a small rule engine turns hand poses into commands, and an ESP8266 access point switches LEDs — plus a motor when you wire the optional transistor stage. A phone can join the ESP8266's Wi-Fi network and use the built-in dashboard, while the laptop runs the vision pipeline and training tools.

Nothing leaves your local network: camera frames are processed on the laptop, the phone talks directly to the ESP8266, and the only external download is the pretrained MediaPipe hand model fetched by setup if it is missing.

![GestureGrid wiring diagram](wiring.png)

**New here or preparing for a demo?** Read [learn.md](learn.md) — a friendly, diagram-filled guide with a glossary, demo script, and teacher Q&A.

## Table of Contents

- [Simple Learn Guide](learn.md)
- [Features](#features)
- [How It Works](#how-it-works)
- [Gestures and Default Actions](#gestures-and-default-actions)
- [Hardware and Wiring](#hardware-and-wiring)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Quick Start](#quick-start)
  - [Firmware](#firmware)
  - [Run Without Hardware](#run-without-hardware)
- [Configuration](#configuration)
- [Using the App](#using-the-app)
- [Training and Data](#training-and-data)
  - [Guided Trainer](#guided-trainer)
  - [Auto-Training](#auto-training)
  - [Verified Tolerance Data](#verified-tolerance-data)
  - [Training from Saved Files](#training-from-saved-files)
  - [Run Logs](#run-logs)
  - [Data Layout](#data-layout)
- [HTTP API](#http-api)
- [Phone Dashboard](#phone-dashboard)
- [Project Structure](#project-structure)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Performance and Camera Tips](#performance-and-camera-tips)
- [Security and Privacy](#security-and-privacy)
- [Limitations and Ideas](#limitations-and-ideas)
- [Contributing](#contributing)
- [License](#license)
- [Acknowledgements](#acknowledgements)

## Features

- **Snap to toggle** the main LED.
- **Hold a peace sign** to keep the peace LED on; it releases automatically when you drop the pose or the laptop stops refreshing it.
- **Pinch to toggle** the optional motor output (D5 is an open placeholder until the transistor stage is wired).
- **Local ESP8266 access point** with a built-in phone dashboard and PIN protection.
- **No hardware required for development**: `sim_esp.py` fakes the ESP8266 on localhost.
- **Guided trainer** for teaching extra poses and improving recognition for your own hand and lighting.
- **Automatic training data collection**: confirmed gestures are stored as compact tolerance records and trainer-compatible feature windows.
- **Rotating data files**: tolerance files roll over every 100 entries; run logs are kept per application start.
- **Clear terminal feedback**: colourised CLI status lines and plain-text logs under `data/log/`.
- **OpenCV preview** with hand landmarks, FPS, current output states, and tracking status.
- **Cross-platform camera capture** using a threaded OpenCV pipeline: V4L2/MJPG on Linux, DirectShow or Media Foundation on Windows, and AVFoundation on macOS, with automatic recovery if the camera stalls.
- **No cloud service, account, or internet connection required at runtime.**

## How It Works

```text
 Webcam
   │
   ▼
 Camera thread ──► MediaPipe Gesture Recognizer (bundled .task model)
   │                         │
   │                         ├──► gesture rules: snap / pinch / peace
   │                         └──► optional Brain model (trained on your examples)
   │                                      │
   └──────────────────────────────────────▼
                                  Engine: emits events
                                      │
                     ┌────────────────┼──────────────────┐
                     ▼                ▼                  ▼
              Board HTTP client   tolerance data     CLI + run log
                     │             data/*/*.json     data/log/run_XXX.log
                     ▼
              ESP8266 access point
                     │
          ┌──────────┼──────────┬──────────┐
          ▼          ▼          ▼          ▼
         D1         D2         D5         D6
        LED     PEACE LED    Motor gate   RED LED
                     │
                     ▼
             Phone dashboard
            http://192.168.4.1
```

1. `vision/camera.py` opens the webcam on a background thread and always serves the newest frame.
2. `vision/recognizer.py` sends a resized frame to MediaPipe and returns the detected hand label, confidence, pixel landmarks, and world landmarks. If the full frame misses a hand, it retries on the middle half of the frame (a 2× zoom) and stays on the zoomed view while the hand remains in it, which helps at longer distances.
3. `vision/engine.py` detects snap, pinch, peace, thumb-up/thumb-down, and learned poses using hand geometry and optional model probabilities.
4. `main.py` applies actions from `config.json`, updates the OpenCV overlay, records verified tolerance data, and updates the CLI log.
5. `devices/device.py` sends commands to the ESP8266 over HTTP using the `X-Pin` header. Without `--esp`, it updates simulated states locally.

## Gestures and Default Actions

The default `config.json` maps gestures to channels like this:

| Gesture     | Action | Channel | Output       | How it works                                                                                                         |
| ----------- | ------ | ------- | ------------ | -------------------------------------------------------------------------------------------------------------------- |
| `snap`      | toggle | 0       | LED          | Thumb and middle finger make a quick snap motion.                                                                    |
| `peace`     | hold   | 1       | PEACE LED    | Index and middle fingers extended while ring and pinky are folded. Stays on while held, releases when the pose ends. |
| `pinch1`    | toggle | 2       | Motor output | One thumb–index pinch; fires when the pinch is confirmed, not on release.                                            |
| `thumbup`   | on     | 3       | RED LED      | Hold a thumbs-up for about 0.8 seconds; the red LED turns on and stays on.                                           |
| `thumbdown` | off    | 3       | RED LED      | Hold a thumbs-down for about 0.8 seconds; the red LED turns off and stays off.                                       |

Notes:

- The third output label in the bundled `config.json` is currently `NO DEVICE SET`; the bundled dashboard labels the four channels `LED`, `PEACE LED`, `MOTOR`, and `RED LED`. Edit both `config.json` and the dashboard label list if you want matching names everywhere.
- `pinch2` is supported by the rule engine. If `pinch2` is present in `actions`, two confirmed pinches fire `pinch2` and a single pinch fires `pinch1` after a 0.6-second timeout. With no `pinch2` entry, a single pinch fires `pinch1` immediately when the pinch is confirmed. Pinch detection requires two matching frames in a row and only re-arms after the hand opens, so single-frame glitches, open palms, fists, and snap-like poses do not fire it. Pinch tolerances are slightly relaxed for smaller, more distant hands.
- `thumbup` and `thumbdown` are recognised held poses (about 0.8 seconds) and can be mapped in `config.json`; by default `thumbup` latches the red LED on and `thumbdown` latches it off.
- If you start the app with `--mic`, a snap event is accepted only within 0.45 seconds of a detected microphone click, provided the optional microphone module is available. Without it, the app still runs and uses the normal visual snap rule.
- Repeated identical gestures are not locked out by a strict guardrail; the rule engine uses its own timing windows to avoid accidental repeats.

## Hardware and Wiring

### Parts

- NodeMCU ESP8266 board (ESP-12E module is typical).
- Breadboard and jumper wires.
- 220–330 Ω resistors for LEDs.
- Three LEDs: main LED, peace LED, and red thumbs-up LED.
- Small DC motor (optional — only needed for the motor stage).
- NPN transistor, such as 2N2222, as a low-side motor switch (optional — for the motor stage).
- 1 kΩ resistor for the transistor base (already in place on D5 as the demo placeholder).
- 1N4007 flyback diode across the motor (optional — for the motor stage).
- Breadboard power supply with a 5–12 V source rated for the motor (optional — for the motor stage).
- A laptop with a webcam for the gesture pipeline.

### Pin mapping

The firmware defaults are in `firmware/gesturegrid_esp/config.h`:

```cpp
const int N = 4;
const int PINS[N] = {D1, D2, D5, D6};
const bool ACTIVE_LOW[N] = {false, false, false, false};  // true = active-low relay
```

| Channel | NodeMCU pin | Default purpose | Notes                                                                                                                      |
| ------- | ----------- | --------------- | -------------------------------------------------------------------------------------------------------------------------- |
| 0       | D1          | LED             | Signal → 220–330 Ω → LED long leg (anode); short leg (cathode) → GND.                                                      |
| 1       | D2          | PEACE LED       | Same LED wiring; on only while peace is held.                                                                              |
| 2       | D5          | Motor gate      | D5 → 1 kΩ → 2N2222 base; emitter → GND; collector → motor negative; motor positive → external supply positive.             |
| 3       | D6          | RED LED         | Signal → 220–330 Ω → red LED long leg (anode); short leg (cathode) → GND; thumbs-up turns it on, thumbs-down turns it off. |

Avoid D3/GPIO0 and D4/GPIO2 for LEDs that pull the pin low at boot; they are boot-strapping pins on the ESP8266, so use D6 or D7 for extra outputs.

Motor protection and power:

- Connect the 1N4007 across the motor, cathode to the positive supply side and anode to the collector side, to absorb back-EMF when the motor stops.
- Connect the external supply ground to the NodeMCU ground so the transistor base has a common reference.
- Do **not** power the motor from a GPIO pin or from the NodeMCU 3.3 V rail.
- Check your transistor's pinout in its datasheet; package pinouts vary.
- For an active-low relay board instead of a transistor, set the matching `ACTIVE_LOW` entry to `true` in `config.h`.

Only use a power supply appropriate for your motor and wiring. If you are not comfortable with electronics, prototype with the LEDs first and leave the motor channel disconnected.

**Current demo build:** the three LEDs are wired, while D5 is a motor placeholder with the 1 kΩ base resistor left in place. No motor is required for the demo — the three LEDs work on their own. The wiring diagram's optional lower panel shows the extra transistor, flyback diode, and separate supply needed before connecting a motor.

## Getting Started

### Prerequisites

- **Windows 10/11, macOS 12+, or a modern Linux distribution.**
- **Python 3.9 or newer** with `venv` and `pip` support (Python 3.11+ recommended). On Windows, install Python from [python.org](https://www.python.org/downloads/) with the Python launcher and "Add python.exe to PATH" enabled.
- A webcam that OpenCV can open. On macOS, grant camera access to Terminal (or your IDE) when prompted under **System Settings → Privacy & Security → Camera**. On Windows, check **Settings → Privacy & security → Camera**.
- Optional: Arduino IDE or Arduino CLI with the ESP8266 board package for flashing the firmware.
- Optional on Linux: `v4l2-ctl` from `v4l-utils` lets the camera code request steady frame timing. Everything works without it:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip v4l-utils
```

No `wget` or other downloader is required; the launcher downloads the model with Python's built-in `urllib`.

### Quick Start

`run.py` is the cross-platform setup and launch helper. It uses only the Python standard library, so it works before any packages are installed. Run these commands from the project root; use `python3` on macOS/Linux and `py` (or `python`) on Windows.

| Platform       | Setup                             | Start the app                                  |
| -------------- | --------------------------------- | ---------------------------------------------- |
| Windows        | `py run.py setup`                 | `py run.py 2468`                               |
| macOS          | `python3 run.py setup`            | `python3 run.py 2468`                          |
| Linux          | `python3 run.py setup`            | `python3 run.py 2468`                          |
| Shell wrappers | `bash run.sh setup` (macOS/Linux) | `bash run.sh 2468` or `run.bat 2468` (Windows) |

1. Install and prepare the local environment (needs internet the first time):

   ```bash
   # Windows
   py run.py setup

   # macOS or Linux
   python3 run.py setup
   ```

   The launcher creates `.venv`, installs `requirements.txt` (`mediapipe` and `opencv-python`), and downloads `models/gesture_recognizer.task` through HTTPS if it is missing. The model is about 8 MB and is also stored in the repository for offline use. Windows virtual environments keep Python in `.venv\Scripts\python.exe`; macOS and Linux use `.venv/bin/python`.

2. Flash the ESP8266 firmware. See [Firmware](#firmware).

3. Power the ESP8266 and join the Wi-Fi network `GestureGrid` with the password you set in the sketch (default `ESPSmartHome`).

4. From the project root, start the laptop app with your PIN:

   ```bash
   # Windows
   py run.py 2468

   # macOS or Linux
   python3 run.py 2468
   # or: bash run.sh 2468
   ```

   This launches `main.py --esp 192.168.4.1 --pin YOUR_PIN` using the project virtual environment, checks the model, and passes any extra options through. For example, `py run.py 2468 --camera 1` or `python3 run.py 2468 --camera 1`.

5. Open the phone dashboard at [http://192.168.4.1](http://192.168.4.1) and enter the PIN. The default example PIN is `2468`; change it in the firmware before real use.

6. Show an open hand to the camera. The preview should say `TRACKING`; use the gestures in the table above.

If you prefer plain commands, `python3 main.py` (Windows: `py main.py`) and `python3 train.py` also work. They automatically relaunch through the platform's `.venv` Python (`bootstrap.py`) when the system Python lacks OpenCV and MediaPipe. You can pass `--esp 192.168.4.1 --pin 2468` explicitly. On Windows, `run.bat` finds `py -3` or `python` and forwards all arguments to `run.py`, so `run.bat 2468` is equivalent to `py run.py 2468`.

### Firmware

The sketch is in `firmware/gesturegrid_esp/`:

- `gesturegrid_esp.ino` — Wi-Fi AP, HTTP routes, hold timing, PIN lockout.
- `config.h` — output count, pins, and active-low flags.
- `dashboard.h` — embedded copy of the phone dashboard.

Before flashing, edit these values at the top of `gesturegrid_esp.ino`:

```cpp
const char* WIFI_NAME = "GestureGrid";
const char* WIFI_PASS = "ESPSmartHome";   // 8+ characters
const char* PIN = "2468";
```

Then edit `config.h` if your output wiring differs.

Using the Arduino IDE:

1. Install the ESP8266 board package using the Boards Manager URL `https://arduino.esp8266.com/stable/package_esp8266com_index.json`.
2. Select **NodeMCU 1.0 (ESP-12E Module)** (or the matching board).
3. Open `firmware/gesturegrid_esp/gesturegrid_esp.ino`.
4. Connect the board over USB, select its serial port, and upload.
5. If the board is not detected, check the USB cable, serial permissions, and port name. On Linux the user usually needs `dialout` group membership or a udev rule.

Using Arduino CLI:

```bash
arduino-cli core update-index
arduino-cli core install esp8266:esp8266 \
  --additional-urls https://arduino.esp8266.com/stable/package_esp8266com_index.json
arduino-cli compile --fqbn esp8266:esp8266:nodemcuv2 firmware/gesturegrid_esp
arduino-cli upload --fqbn esp8266:esp8266:nodemcuv2 -p /dev/ttyUSB0 firmware/gesturegrid_esp
```

Replace `/dev/ttyUSB0` with your board's port. If you change `web/dashboard.html`, copy the updated page into `firmware/gesturegrid_esp/dashboard.h` before compiling.

After flashing, the ESP8266 creates a Wi-Fi access point at `192.168.4.1` (channel 1, up to 8 stations) and starts a captive DNS helper. Unknown HTTP paths serve the dashboard so phones can open the page easily; use `http://192.168.4.1` if the captive portal prompt does not appear.

### Run Without Hardware

You can develop and test without an ESP8266 on any platform:

```bash
# Terminal 1: fake ESP on http://127.0.0.1:8080 with PIN 2468
python3 run.py sim            # Windows: py run.py sim

# Terminal 2: simulated board (no network at all)
python3 main.py               # Windows: py main.py

# Or talk to the simulator from Terminal 2
python3 main.py --esp 127.0.0.1:8080 --pin 2468
```

The simulator serves `web/dashboard.html` on `http://127.0.0.1:8080` and mimics the firmware endpoints. `sim_esp.py` has four hard-coded outputs, PIN `2468`, and reports `activeClients: 1`.

## Configuration

`config.json` controls the output names and which gesture triggers which action:

```json
{
  "outputs": ["LED", "PEACE LED", "NO DEVICE SET", "RED LED"],
  "actions": {
    "snap": ["toggle", 0],
    "peace": ["hold", 1],
    "pinch1": ["toggle", 2],
    "thumbup": ["on", 3],
    "thumbdown": ["off", 3]
  }
}
```

- `outputs` is the list of channel labels. Channel numbers in `actions` index into this list.
- Each action is `["action", channel]` or `["action", on_off_value]` for the `all` action.
- Supported actions:
  - `toggle` — flip the channel state.
  - `on` / `off` — set the channel explicitly.
  - `hold` — hold the channel on while the gesture is active; releases when the gesture ends and is also refreshed every 0.6 seconds so the ESP firmware's 2-second hold timeout does not fire while the laptop is alive.
  - `release` — release a held output (used internally by the app for hold gestures).
  - `all` — set every channel on (`1`) or off (`0`).
- Recognised gesture keys include `snap`, `peace`, `pinch1`, `pinch2`, `thumbup`, `thumbdown`, and trained pose names. Unknown gesture keys are ignored.
- Changing output names in `config.json` does not rewrite the embedded dashboard names. Update `web/dashboard.html` (and `firmware/gesturegrid_esp/dashboard.h` if flashing) separately.

## Using the App

The main window is an OpenCV preview titled `GestureGrid`:

- Hand landmarks are drawn over your hand.
- Bottom-left status shows the last gesture note, or `TRACKING` with the detected label/confidence when a hand is visible, or `NO HAND` when the hand is out of frame.
- Top-left shows the current output states or an ESP connection error.
- Top-right shows the camera FPS.
- Bottom-right lists keyboard shortcuts.

Keyboard controls:

| Key          | Action                                                                     |
| ------------ | -------------------------------------------------------------------------- |
| `C`          | Switch to the next colour camera, skipping an infrared camera if detected. |
| `X`          | Remove the last auto-learned example from `data/auto.jsonl`.               |
| `Q` or `Esc` | Quit the app.                                                              |

Hold gestures stay on while held, and the app sends a release command when the pose disappears. If the laptop crashes or is unplugged, the firmware turns a held output off after about 2 seconds without a refresh.

### Command-line options

`python3 main.py [options]`:

| Option       | Default  | Description                                                                        |
| ------------ | -------- | ---------------------------------------------------------------------------------- |
| `--esp HOST` | disabled | ESP8266 address, usually `192.168.4.1`. Omit to use simulated board states.        |
| `--pin PIN`  | `2468`   | PIN sent as the `X-Pin` header.                                                    |
| `--camera N` | `0`      | Camera index passed to OpenCV. Try `1`, `2`, etc. if the default camera fails.     |
| `--mic`      | off      | Optional microphone click gate for snaps; requires the optional microphone module. |

The cross-platform launcher wraps these options:

| Command                          | What it does                                                                 |
| -------------------------------- | ---------------------------------------------------------------------------- |
| `python3 run.py setup`           | Create `.venv`, install dependencies, download the model, then exit.         |
| `python3 run.py [PIN] [options]` | Launch `main.py --esp 192.168.4.1 --pin PIN [options]` (default PIN `2468`). |
| `python3 run.py train [options]` | Launch the guided trainer with the project environment.                      |
| `python3 run.py sim`             | Run the fake ESP8266 dashboard at `127.0.0.1:8080`.                          |
| `python3 run.py test [options]`  | Run the unittest suite from the project root.                                |

On Windows use `py run.py ...` (or `run.bat ...`). On macOS and Linux, `bash run.sh ...` forwards the same arguments to `run.py`. If `--esp` is supplied, the launcher keeps your address; if only `--pin` is supplied, it adds the default ESP address. `python3 main.py` remains available for direct use and accepts the same options shown above.

### Error output

Expected problems are shown as a short `✖` message with a hint instead of a Python traceback, for example:

```text
  ✖  Cannot open camera 0.
     Close other apps using the camera, check camera permission, or try another camera with `--camera 1`.
```

This covers bad arguments, missing camera or model, invalid `config.json`, damaged training/model files, failed setup/downloads, and a busy simulator port. The same error is saved to the current `data/log/run_*.log`.

MediaPipe, OpenCV, and Qt native log lines are hidden by default so only GestureGrid status, events, and errors are shown. To see those native logs and full tracebacks while debugging, set `GESTUREGRID_DEBUG=1` (`$env:GESTUREGRID_DEBUG = "1"` in PowerShell).

## Training and Data

Rules work immediately; training adds a small personal classifier on top of MediaPipe. The classifier is a small NumPy network (`vision/brain.py`) trained on hand-feature sequences collected over a 0.8-second window.

### Guided Trainer

```bash
# Any platform (no activation needed):
python3 run.py train       # macOS / Linux
py run.py train            # Windows

# Or activate .venv yourself and run the trainer:
source .venv/bin/activate          # macOS / Linux
.venv\Scripts\activate             # Windows cmd.exe
.venv\Scripts\Activate.ps1         # Windows PowerShell
python train.py
```

The trainer window shows hand landmarks, the current gesture label, and how many examples you have saved (towards a suggested target of 30).

1. Perform the displayed gesture and press `SPACE` immediately. For held poses, press `SPACE` while holding the pose.
2. Press `N` to move to the next label.
3. Press `U` to remove the last saved example.
4. Press `T` to train. The score is measured on examples held back from a test model.
5. Press `Q` or close the window to quit.

Collect examples from several people and lighting conditions. For `other`, relax your hand, wave, move your fingers, and include normal background-motion frames.

Trainer keys:

| Key         | Action                                                                    |
| ----------- | ------------------------------------------------------------------------- |
| `SPACE`     | Save the current 0.8-second feature window as the current label.          |
| `N`         | Switch to the next label.                                                 |
| `U`         | Undo the last saved example in `data/manual.jsonl`.                       |
| `T`         | Train `models/custom.npz` from `data/manual.jsonl` and `data/auto.jsonl`. |
| `Q` / `Esc` | Quit.                                                                     |

`train.py --camera N` (or `python3 run.py train --camera N`) selects another camera.

### Auto-Training

Once you have saved your own manual examples:

- Confirmed actions are also appended to `data/auto.jsonl` (newest 400 lines are kept), except thumb poses.
- Idle hand frames are saved as `other` after 15 seconds without an event.
- At the next app start, if `data/auto.jsonl` is newer than `models/custom.npz` (or the model does not exist yet), `main.py` automatically retrains from `data/manual.jsonl` and `data/auto.jsonl`.

The automatic data can learn mistakes. Press `X` in the main app to remove the last auto example, or delete `data/auto.jsonl` and retrain.

### Verified Tolerance Data

Every confirmed `snap`, `peace`, or `pinch` action is also saved as a training record under a per-gesture folder. `pinch1`/`pinch2` both map to the `pinch` folder.

```text
data/snap/snap_001.json
data/peace/peace_001.json
data/pinch/pinch_001.json
```

- Each file holds up to **100 records**, then the next record goes to `_002.json`, `_003.json`, and so on.
- Each record includes the rule measurements (`gap`, `index`, `land`, `spread`, palm `size`, and finger `reach`), saved timestamp, confidence, raw MediaPipe label, and the 0.8-second feature window (`t`, `f`) used by the trainer.
- Writes are atomic (temporary file then replace). A corrupt tolerance JSON file is renamed with a `.corrupt` suffix instead of crashing the app.
- To clear bad examples, delete the relevant file or folder.

### Training from Saved Files

`train.py --files` trains once and exits without opening a camera:

```bash
python3 train.py --files \
  data/manual.jsonl \
  data/snap/*.json data/peace/*.json data/pinch/*.json
```

- `--files` accepts JSONL files and tolerance JSON files (arrays of records).
- Training requires at least **15 `other` examples** and at least **15 examples of one other gesture label**.
- The result is saved to `models/custom.npz`.
- The guided trainer counts only `data/manual.jsonl` in its on-screen counters; tolerance files are separate unless you pass them explicitly.
- To reuse another person's setup as a base, combine JSONL files:

```bash
python3 train.py --files data/manual.jsonl other_person_manual.jsonl
```

The bundled `models/gesture_recognizer.task` is MediaPipe's pretrained hand gesture model; `models/custom.npz` is your small personal classifier.

### Run Logs

Each start of `main.py` creates the next plain-text log in `data/log/`:

```text
data/log/run_001.log
data/log/run_002.log
data/log/run_003.log
```

Each log captures the startup banner, status lines, and every gesture event with a timestamp, for example:

```text
  ◆ G E S T U R E G R I D
  ────────────────────────────────────────────
  ✔ Model    rules only (run train.py)
  ✔ snap     toggle LED
  ✔ peace    hold PEACE LED
  ✔ pinch1   toggle NO DEVICE SET
21:37:19  ▸ SNAP  >  TOGGLE LED
21:37:19  ▸ PINCH1  >  TOGGLE NO DEVICE SET
```

- Log files are plain text without terminal colour codes.
- Numbering scans existing `run_*.log` files and uses the next number after the highest one; if all logs are removed it starts at `run_001.log` again.
- `main.py` closes the log on normal exit; writes are flushed after every line.
- `train.py` does not create run logs; its training result is printed to the terminal.

### Data Layout

Runtime data is created under `data/`:

```text
data/
├── manual.jsonl                 # saved with SPACE in the guided trainer
├── auto.jsonl                   # automatic examples from main.py (newest 400)
├── snap/
│   └── snap_001.json            # up to 100 verified records per file
├── peace/
│   └── peace_001.json
├── pinch/
│   └── pinch_001.json
└── log/
    ├── run_001.log
    └── run_002.log
```

`data/` is personal runtime data. Do not commit or share raw logs, tolerance files, or training datasets without reviewing them for personal information.

## HTTP API

The ESP8266 serves these routes on `http://192.168.4.1`. Every `/api/*` request requires the header `X-Pin: YOUR_PIN`.

| Method | Route               | Description                                                                        |
| ------ | ------------------- | ---------------------------------------------------------------------------------- |
| `GET`  | `/api/status`       | Return current output states and Wi-Fi client count.                               |
| `POST` | `/api/toggle?ch=N`  | Toggle channel `N` (`0` to `N-1`).                                                 |
| `POST` | `/api/set?ch=N&v=1` | Set channel `N` explicitly on (`1`) or off (`0`).                                  |
| `POST` | `/api/set?ch=N&v=h` | Hold channel `N` on; firmware turns it off after about 2 seconds unless refreshed. |
| `POST` | `/api/all?on=1`     | Turn all channels on (`on=1`) or off (`on=0`).                                     |
| `GET`  | any other path      | Serve the embedded phone dashboard.                                                |

Example status response:

```json
{ "states": [1, 0, 0], "activeClients": 2 }
```

Response and error details:

- Successful control requests return the updated status JSON.
- Missing or wrong PIN returns HTTP `401` with `wrong pin`.
- If the `X-Pin` header is present and wrong five times, the firmware locks API access for 30 seconds and returns HTTP `429` with `locked`.
- Channel changes are debounced by about 250 ms in the firmware.
- `activeClients` comes from `WiFi.softAPgetStationNum()`, the number of devices connected to the ESP8266 access point, not the number of API calls.

Example requests with `curl`:

```bash
curl -H "X-Pin: 2468" http://192.168.4.1/api/status
curl -X POST -H "X-Pin: 2468" "http://192.168.4.1/api/toggle?ch=0"
curl -X POST -H "X-Pin: 2468" "http://192.168.4.1/api/set?ch=1&v=1"
curl -X POST -H "X-Pin: 2468" "http://192.168.4.1/api/all?on=0"
```

The local simulator (`sim_esp.py`) implements the same `/api/status`, `/api/toggle`, `/api/set`, and `/api/all` routes on `127.0.0.1:8080` with PIN `2468`.

## Phone Dashboard

Open `http://192.168.4.1` after joining the ESP8266 Wi-Fi. The dashboard is a single self-contained HTML page (`web/dashboard.html`, also embedded in `dashboard.h`).

- Enter the PIN to unlock; the PIN is sent as `X-Pin` with every request and saved in browser `localStorage`.
- The page polls `/api/status` about once per second.
- Output buttons show the current channel states and can toggle each channel.
- `ALL ON` and `ALL OFF` control every channel.
- The status message reports unlocked, wrong PIN, locked for 30 seconds, or not connected.
- The footer shows the number of clients connected to the ESP8266 access point.
- A QR code link can prefill the PIN using a URL fragment like `http://192.168.4.1/#pin=2468`; the script stores it and removes the hash from the address bar. Keep such QR codes private.

The dashboard labels are currently `LED`, `PEACE LED`, `MOTOR`, and `RED LED`; the `config.json` third output is labelled `NO DEVICE SET`. Update both places if you rename outputs.

## Project Structure

```text
ESPSmartGesture/
├── main.py                      # entry point: camera loop, event handling, overlay
├── train.py                     # guided trainer and --files one-shot training
├── cli.py                       # coloured terminal output and per-run log tees
├── ui.py                        # OpenCV window, chips, hand skeleton drawing
├── config.json                  # outputs and gesture-to-action mapping
├── run.py                       # cross-platform setup and launcher (stdlib only)
├── run.sh                       # macOS/Linux wrapper for run.py
├── run.bat                      # Windows wrapper for run.py
├── bootstrap.py                 # picks the platform .venv Python for direct entry points
├── .gitattributes               # keeps .bat CRLF and .sh/.py LF
├── sim_esp.py                   # fake ESP8266 HTTP server on localhost
├── requirements.txt             # Python dependencies (mediapipe, opencv-python)
├── README.md
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── SECURITY.md
├── CHANGELOG.md
├── LICENSE
├── wiring.png                   # wiring diagram
├── models/
│   └── gesture_recognizer.task  # bundled MediaPipe gesture model (about 8 MB)
├── vision/
│   ├── camera.py                # cross-platform threaded camera capture (V4L2/DirectShow/MSMF/AVFoundation)
│   ├── recognizer.py            # MediaPipe Gesture Recognizer wrapper
│   ├── engine.py                # snap, pinch, peace, thumb, and model rules
│   ├── brain.py                 # NumPy feature-sequence classifier and trainer
│   ├── smooth.py                # landmark smoothing
│   └── tolerance.py             # verified gesture records and rotating JSON files
├── devices/
│   └── device.py                # ESP HTTP client and simulated board states
├── web/
│   └── dashboard.html           # phone dashboard source
├── firmware/
│   └── gesturegrid_esp/
│       ├── gesturegrid_esp.ino  # ESP8266 AP, API, hold logic, PIN lockout
│       ├── config.h             # pin numbers and active-low flags
│       └── dashboard.h          # embedded dashboard page
├── tests/
│   ├── __init__.py
│   ├── test_cli_errors.py       # clean error output, quiet native logs, failure messages
│   ├── test_cli_log.py          # CLI log naming and plain-text output tests
│   ├── test_engine_pinch.py     # pinch debounce, far-distance tolerance, re-arm, and pinch2 tests
│   ├── test_platform.py         # Windows/macOS/Linux launcher and camera selection tests
│   └── test_recognizer_zoom.py  # center-crop zoom fallback, sticky zoom, and landmark mapping tests
└── data/                        # runtime training, tolerance, and log files
```

## Testing

The project uses Python's standard-library `unittest`; no extra test runner is required.

```bash
# Any platform; creates/uses .venv automatically
python3 run.py test -v       # macOS / Linux
py run.py test -v            # Windows

# Or run the suite directly inside the virtual environment
.venv/bin/python -m unittest discover -s tests -t . -v                 # macOS / Linux
.venv\Scripts\python -m unittest discover -s tests -t . -v            # Windows
```

The current suite has 38 tests. It checks pinch debounce and contact timing (open-palm glitches, fists, snap poses, far-distance pinch tolerances, holding, re-arming, dropped hands, and double-pinch handling), center-crop zoom fallback and landmark mapping in the recognizer, per-run CLI log creation, numeric rotation, plain-text log output, clean error messages, quiet native stderr handling, bad-argument and missing-camera/model failures, virtual-environment path selection on POSIX and Windows, launcher argument defaults/PIN handling/explicit ESP addresses, and camera backend and device selection on Linux, macOS, and Windows.

Also useful after changes:

```bash
python3 -m py_compile bootstrap.py run.py main.py train.py cli.py sim_esp.py ui.py tests/test_cli_errors.py tests/test_engine_pinch.py tests/test_recognizer_zoom.py vision/camera.py vision/brain.py vision/engine.py vision/recognizer.py vision/tolerance.py
python3 run.py --help
python3 main.py --help
python3 train.py --help
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for firmware compile checks and test expectations when adding features.

## Troubleshooting

### The app cannot open the camera

- Close other apps that may be using the webcam.
- Try another index: `python3 run.py 2468 --camera 1` / `py run.py 2468 --camera 1` (or `python3 main.py --camera 1`).
- Press `C` in the app to cycle colour cameras; the app tries to skip the infrared camera.
- **macOS:** allow camera access for Terminal or your IDE in **System Settings → Privacy & Security → Camera**, then restart the app.
- **Windows:** check **Settings → Privacy & security → Camera** and make sure desktop apps can access the camera. Close Teams/Zoom/browser tabs that may hold the camera.
- **Linux:** check that your user can access the camera device (often the `video` group) and that `/dev/video*` exists.
- If the camera opens but no frames arrive, unplug and reconnect it; the camera thread retries automatically.

### `Model not found` or missing `gesture_recognizer.task`

Run the setup command for your platform:

```bash
python3 run.py setup    # macOS / Linux
py run.py setup         # Windows
bash run.sh setup       # macOS / Linux wrapper
```

Or download the model manually from the URL in `run.py`:

```text
https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/latest/gesture_recognizer.task
```

Save it as `models/gesture_recognizer.task`.

### `python3 main.py` fails with `ModuleNotFoundError: cv2`

Run setup first so `.venv` exists and contains the dependencies:

```bash
python3 run.py setup    # macOS / Linux
py run.py setup         # Windows
```

If `.venv` exists, `main.py` and `train.py` automatically relaunch themselves through the platform's virtual-environment Python (`.venv/bin/python` on macOS/Linux, `.venv\Scripts\python.exe` on Windows) when the system Python lacks OpenCV or MediaPipe. Prefer `run.py` or `run.sh`/`run.bat` for day-to-day launches.

### MediaPipe logs or `Corrupt JPEG ...` warnings fill the terminal

MediaPipe/LiteRT, OpenCV, and Qt can print native `INFO`/`WARNING` lines; some webcams also emit JPEG decoder warnings. GestureGrid hides those native stderr lines in normal use so errors and status stay clean. If they still appear, check that `GESTUREGRID_DEBUG` is not set (`unset GESTUREGRID_DEBUG` on macOS/Linux or `Remove-Item Env:GESTUREGRID_DEBUG` in PowerShell). While debugging, you can opt in with `GESTUREGRID_DEBUG=1`; clean run logs are written under `data/log/`.

### A clean `✖` error is shown

Read the hint on the line below the message. Errors are also saved in the latest `data/log/run_*.log`. Re-run with `GESTUREGRID_DEBUG=1` to show native library output and the full Python traceback when reporting a problem.

### Windows or macOS setup problems

- On Windows, use `py run.py ...` (or `run.bat ...`). If `py` is not found, reinstall Python from [python.org](https://www.python.org/downloads/) with the Python launcher enabled, or use `python run.py ...`.
- If `run.bat` closes immediately when double-clicked, run it from Command Prompt or PowerShell so the error message stays visible.
- If PowerShell blocks `.venv\Scripts\Activate.ps1`, skip activation and use `py run.py train` or `py run.py test -v`; the launcher always uses `.venv` directly.
- On macOS, use `python3`, not `python`, unless you installed a separate Python 3 command. If a camera error mentions AVFoundation permissions, grant camera access in **System Settings → Privacy & Security → Camera** and restart Terminal.
- On Apple Silicon, install the native arm64 Python build (python.org or Homebrew) rather than running an x86 Python under Rosetta, so MediaPipe and OpenCV wheels match.

### The ESP says `ESP OFFLINE` or `WRONG PIN / LOCKED`

- Confirm the ESP8266 is powered and you are connected to its `GestureGrid` Wi-Fi network.
- Confirm the ESP IP is `192.168.4.1` and your PIN matches the sketch.
- After five wrong PIN attempts, wait 30 seconds for the lockout to expire.
- If the board is not detected when flashing, check the USB cable, serial port, and permissions. On Linux, ensure your user is in the `dialout` group or install a udev rule for the USB serial adapter.

### The motor does not spin

- Remember the motor is on channel 2 (D5) and is triggered by a pinch (`pinch1` in `config.json`).
- Check the external motor power supply and common ground.
- Check the transistor pinout against its datasheet; a swapped emitter/collector or base will stop the switch from working.
- Check the flyback diode orientation and wiring.
- Test with the dashboard `MOTOR` button or `ALL ON` to separate a gesture-recognition problem from a wiring problem.
- Never connect the motor directly to a NodeMCU pin.

### Gestures are missed or trigger too easily

- Put your hand fully in frame, roughly arm's length away (or farther back for distance testing — the recognizer retries with a center zoom when the full frame misses), with the palm facing the camera. For the farthest reliable pinch, keep the hand near the center of the frame.
- Avoid strong backlighting or pointing the camera at a bright window/sky.
- Keep one hand in view at a time; the main app uses `Recognizer(hands=1)`.
- Check the bottom-left preview status: `NO HAND` means the recognizer is not seeing a hand; `TRACKING` means it is.
- Improve lighting or train a personal model with `train.py`.

### The trainer says it needs more examples

Training requires at least 15 `other` examples and at least 15 examples of one non-other label. The on-screen message shows your current counts, for example `NEED 15+ OTHER (8) AND 15+ ONE GESTURE (BEST 12)`. Save more examples with `SPACE` (target 30 of each), or include tolerance files via `--files`.

### Dashboard shows different output names from the console

`config.json` controls the console/app labels, while `web/dashboard.html` and `firmware/gesturegrid_esp/dashboard.h` contain their own label list. Update both files and reflash/re-embed the firmware dashboard if needed.

### I want to start fresh

Delete the relevant runtime files under `data/`:

- `data/manual.jsonl` and `data/auto.jsonl` — training examples.
- `data/snap/`, `data/peace/`, `data/pinch/` — verified tolerance records.
- `data/log/` — run logs.
- `models/custom.npz` — trained personal model.

## Performance and Camera Tips

- `vision/camera.py` tries platform-native backends in order: V4L2 on Linux (with `v4l2-ctl` when available to disable dynamic frame-rate lowering), DirectShow then Media Foundation (MSMF) on Windows, and AVFoundation on macOS. It requests MJPG at 1280×720 and 30 FPS and falls back to the default backend if needed.
- Inference runs on a frame resized to at most 640 pixels wide, then maps landmarks back to the full preview. When a hand is far away and the full frame misses it, the recognizer retries on the middle half of the frame (effectively 2× zoom); while zoom mode is active it uses one inference per frame, and it falls back to the full frame if the hand leaves the zoomed area.
- The preview shows the smoothed FPS in the top-right corner; if it is low, close other camera apps and check USB bandwidth.
- Camera capture runs in its own thread so slow UI drawing does not block frame acquisition.
- Good, even front lighting improves hand detection more than any software setting. Avoid bright windows or the sun directly behind you.
- The main app processes one hand; keep other hands and distracting motion out of the frame while triggering gestures.
- `--mic` is optional and only gates snap events; visual recognition still works without it if the optional microphone module is unavailable.

## Security and Privacy

GestureGrid is designed for a private local network and is not hardened for the public internet.

- Change the example `WIFI_PASS` and `PIN` in `firmware/gesturegrid_esp/gesturegrid_esp.ino` before use.
- The ESP8266 API uses plain HTTP with an `X-Pin` header. The PIN is not encrypted in transit; do not expose the access point or API to untrusted networks.
- The firmware locks API access for 30 seconds after five wrong non-empty PIN attempts.
- The phone dashboard stores the PIN in browser `localStorage`, and QR-code links may contain the PIN in the URL fragment. Do not share those QR codes publicly.
- Camera frames are processed locally and are not uploaded. Training and tolerance files contain hand-feature measurements, not images, but may still be considered personal data; review `data/` before sharing.
- `sim_esp.py` binds only to `127.0.0.1`.
- `run.py setup` (also via `run.sh`/`run.bat`) downloads the MediaPipe model over HTTPS from Google Cloud Storage if `models/gesture_recognizer.task` is missing.

See [SECURITY.md](SECURITY.md) for the full security policy and reporting process.

## Limitations and Ideas

Current limitations:

- Camera and UI paths are implemented for Linux, Windows, and macOS, but day-to-day testing has been on Linux; reports from Windows/macOS webcams are welcome.
- The phone dashboard labels are embedded in `dashboard.html`/`dashboard.h` and are not generated from `config.json`.
- The bundled `config.json` third channel is labelled `NO DEVICE SET` while the dashboard says `MOTOR`.
- The optional `--mic` path expects a microphone module that is not included in this repository.
- Recognition depends on lighting, camera placement, and hand visibility; personal training data is needed for difficult setups.
- The ESP8266 access point is local-only and uses a simple shared PIN.

Ideas for future work:

- Generate dashboard labels from `config.json` at build time.
- Add a settings screen for Wi-Fi/PIN and output names.
- Add more test coverage for gesture rules, tolerance storage, and firmware API behaviour.
- Add a hardware-free end-to-end demo mode with a synthetic hand or recorded frames.
- Support relay boards and additional motor channels.

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup, testing, firmware checks, and pull-request guidance, and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community expectations.

For security issues, please follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## License

This project is licensed under the [MIT License](LICENSE).

## Acknowledgements

- [MediaPipe](https://developers.google.com/mediapipe) Gesture Recognizer for pretrained hand landmarks and gesture labels.
- [OpenCV](https://opencv.org/) for camera capture and the preview UI.
- [ESP8266 Arduino core](https://github.com/esp8266/Arduino) for the Wi-Fi access point and HTTP server.
- Arduino, NodeMCU, and the open-source hardware community for the wiring examples and tooling.
