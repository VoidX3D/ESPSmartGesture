# Security Policy

## Supported versions

GestureGrid is a local prototype. Security fixes are applied to the current `main` branch. Older snapshots or forks may not receive fixes.

## Reporting a vulnerability

Please do **not** open a public issue for a security problem.

If the repository is hosted on GitHub, use GitHub's private vulnerability reporting for this repository when it is available. Otherwise, contact the maintainer privately through GitHub (the repository owner account) with:

- A short description of the issue and its impact.
- The affected commit, file, or endpoint.
- Steps to reproduce it or a minimal proof of concept.
- Any suggested fix or mitigation.

Please avoid including real Wi-Fi passwords, PINs, or personal data. You can expect an acknowledgement as soon as practical; this is a volunteer project, so response times may vary.

## Security model and known limitations

GestureGrid is designed for a private local network, not the public internet:

- The ESP8266 runs its own Wi-Fi access point. The default credentials in `firmware/gesturegrid_esp/gesturegrid_esp.ino` are examples and must be changed before use:
  - `WIFI_NAME = "GestureGrid"`
  - `WIFI_PASS = "ESPSmartHome"`
  - `PIN = "2468"`
- The firmware API uses plain HTTP. Requests are authorised with an `X-Pin` header. The PIN is not encrypted in transit; anyone who can observe the local network can potentially read it.
- Five wrong non-empty PIN attempts trigger a 30-second lockout per firmware boot. This slows guessing but does not make a short numeric PIN strong.
- The phone dashboard stores the PIN in browser `localStorage`, and a QR-code link can put the PIN in the URL hash. Use a unique PIN and avoid sharing the QR image publicly.
- `run.py setup` (also reachable through `run.sh` and `run.bat`) downloads the MediaPipe `.task` model from Google Cloud Storage over HTTPS when the local model file is missing. Review download scripts before running them if your environment requires stricter supply-chain controls.
- Camera frames are processed locally and are not uploaded by this project. Training files, tolerance files, and run logs are written under `data/`; review them before sharing.
- `sim_esp.py` binds only to `127.0.0.1` and is intended for local development without hardware.
- Motor outputs switch a transistor; never power a motor directly from an ESP8266 GPIO, and use a flyback diode for inductive loads.

## Hardening checklist

- Change `WIFI_PASS` and `PIN` in the firmware before deploying.
- Keep the access point isolated from untrusted devices and do not forward its ports to the internet.
- Use a PIN that is not reused anywhere else.
- Check the wiring and power supply before connecting a motor.
- Keep Python dependencies up to date in `.venv`.
- Delete or sanitize `data/` before sharing a project archive.

## Out of scope

- Physical access to the ESP8266, laptop, or wiring.
- Attacks that require an already-compromised computer or browser.
- Denial-of-service against the ESP8266 access point.
- Default credentials left unchanged on a publicly accessible deployment.
