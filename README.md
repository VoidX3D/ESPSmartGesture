# GestureGrid v2_led_motor

![Wiring](wiring.png)

## Gestures
| Gesture | Action |
|---|---|
| snap | toggle LED |
| peace | hold PEACE LED |
| pinch1 | toggle MOTOR |

snap = thumb and middle finger snap. pinch1 = one pinch, pinch2 = two pinches. peace is "hold": on only while you show it.

## Parts
NodeMCU ESP8266, breadboard, jumper wires, 330 ohm resistors, LEDs, small DC motor, NPN transistor (2N2222),
1 k resistor, 1N4007 diode, breadboard power supply with a 7-12 V source.


Check your transistor's pinout in its datasheet. Never run a motor straight from an ESP pin.

## Setup
1. With internet: `bash run.sh setup`
2. Arduino IDE: open firmware/gesturegrid_esp, set the Wi-Fi password and PIN, choose NodeMCU 1.0, upload.
3. Join the GestureGrid Wi-Fi, then `bash run.sh YOUR_PIN`.
4. Phone: http://192.168.4.1 . No hardware: `python3 sim_esp.py`, then `python3 main.py --esp 127.0.0.1:8080`.

Keys: C change camera, X remove the last auto-learned example, Q quit.


## Training
Rules work immediately. Training adds your own model on top.
1. `source .venv/bin/activate`, then `python3 train.py`
2. Do the shown gesture, press SPACE straight after. Held poses: press while holding. N = next.
3. Aim for 30 of each, from several people. For "other": relax, wave, move your fingers.
4. T trains. The score is measured on examples held back from a test model.

**Auto-training:** once you have your own examples, confirmed gestures are saved to data/auto.jsonl
(newest 400) and the model retrains at the next start. It can learn mistakes: press X, or delete data/auto.jsonl.

**Verified tolerance data:** every confirmed snap, peace and pinch is also saved in
`data/snap/snap_001.json`, `data/peace/peace_001.json` and `data/pinch/pinch_001.json`.
Each file holds up to 100 entries, then rolls to `_002.json`, `_003.json`, and so on.
Each entry stores the rule measurements (`gap`, `index`, `land`, `spread`, palm
`size`, finger `reach`), the confidence, the raw MediaPipe label, and the 0.8 s
feature window (`t`, `f`) used by the trainer. Train from these files plus your own
"other" examples with
`python3 train.py --files data/manual.jsonl data/snap/*.json data/peace/*.json data/pinch/*.json`
(15+ `other` and 15+ of each gesture are needed). Delete a file if you want to clear
bad examples.

**Run logs:** each launch of the main app writes a new plain-text log in
`data/log/run_001.log`, `data/log/run_002.log`, and so on. It records the banner,
status lines, and every gesture event with its timestamp, for example
`21:37:19  ▸ SNAP  >  TOGGLE LED`. One file is kept per run.

**Reusing it as a base:** share data/manual.jsonl files and run `python3 train.py --files a.jsonl b.jsonl`.
The result is models/custom.npz. This is a small classifier on top of MediaPipe's pretrained hand model.
