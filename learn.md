# Learn GestureGrid — The Super Simple Guide

> **For friends, demos, and teacher questions.**
> No coding knowledge needed. Read the first two sections and you can already explain the project.

---

## 1. The 10-second explanation

**GestureGrid is a smart light that listens to your hand instead of a switch.**

You show your hand to a webcam. A laptop understands the hand shape. The laptop tells a tiny Wi-Fi board called an ESP8266 what to do. The board turns LEDs on and off.

```text
You move your hand  →  Webcam sees it  →  Laptop understands it  →  ESP8266 switches the LEDs
```

That's it. Everything else is details.

---

## 2. The 30-second explanation

Think of GestureGrid as **three parts working together**:

| Part              | Simple name            | Job                                                                     |
| ----------------- | ---------------------- | ----------------------------------------------------------------------- |
| Webcam + laptop   | **The Eyes and Brain** | Watches your hand, recognises the gesture, decides what command to send |
| ESP8266 (NodeMCU) | **The Hands**          | Receives the command over Wi-Fi and switches the LEDs                   |
| Phone browser     | **The Remote Control** | Opens a small dashboard to turn outputs on/off with your finger         |

**Important:** the camera does **not** plug into the ESP8266. The laptop does the hard thinking because it is much faster than the tiny ESP8266. The laptop then talks to the ESP8266 over its own local Wi-Fi.

---

## 3. The big picture — Figure 1

```mermaid
flowchart LR
    hand["Your hand"] --> cam["Webcam<br/>takes pictures"]
    cam --> laptop["Laptop<br/>Python + OpenCV + MediaPipe"]
    laptop --> rules["Gesture rules<br/>snap / peace / thumbs / pinch"]
    rules --> cmd["Command<br/>LED 1 ON, LED 2 OFF, ..."]
    cmd -->|"Wi-Fi + PIN"| esp["NodeMCU ESP8266<br/>creates its own Wi-Fi"]
    esp --> leds["3 LEDs<br/>D1 main LED · D2 PEACE LED · D6 red LED"]
    phone["Phone dashboard"] -->|"Wi-Fi + PIN"| esp
```

**What to notice in this picture:**

1. The **arrow direction** is the path of information, not electricity.
2. The **laptop is the brain** — it does the camera work and gesture recognition.
3. The **ESP8266 is the switchboard** — it only receives simple commands like "toggle channel 0".
4. The **phone only talks to the ESP8266** — it does not run the camera or AI.

---

## 4. What is each part, really?

### 4.1 The webcam — the eyes

The webcam takes about **30 pictures every second** (30 FPS). Each picture is a frame in a movie.

The laptop flips the picture horizontally so moving your right hand feels like looking in a mirror. It also draws a green skeleton on your hand.

**Important size trick:** the webcam can be 1280×720, but the laptop shrinks the picture to about 640 pixels wide before giving it to MediaPipe. Smaller picture = faster thinking.

**Far-away hand trick:** if your hand is small because it is far from the camera and the full picture misses it, the laptop tries again on just the **middle half** of the picture — like a 2× zoom. If it finds the hand there, it keeps using that zoom until the hand leaves the middle area. The hand points are mapped back so the drawing still lines up with the full picture.

### 4.2 MediaPipe — the hand detector

**MediaPipe** is a pre-made computer-vision tool from Google. We did not train it from scratch. It already knows how to find a hand.

It gives the laptop two things:

1. **21 hand points** (called _landmarks_) — where the wrist, finger joints, and fingertips are.
2. A **gesture name** with a confidence score — for example `Thumb_Up` or `Victory`.

Think of the 21 points like **21 dots connected on a join-the-dots drawing**. Once the dots are known, we can measure distances between them.

```text
         8   12  16  20        <- fingertips
          \  |   |   /
           7 11 15 19         <- knuckles
            \ | | /
             6 10 14 18
              \| |/
               5 9 13 17
                \|/
                 0           <- wrist
```

_(Not exact anatomy — just a simple picture of how the hand points are arranged.)_

### 4.3 The rule engine — the decision maker

The rule engine is ordinary Python code in `vision/engine.py`. It looks at the 21 points and asks simple questions like:

- "Are the thumb and middle finger touching, then suddenly apart?"
- "Are index and middle fingers straight while ring and little fingers are curled?"
- "Did MediaPipe say `Thumb_Up` for at least 0.8 seconds?"

If the answer is yes, it creates an **event**: `snap`, `peace`, `pinch1`, `thumbup`, or `thumbdown`.

### 4.4 The config file — the cheat sheet

`config.json` is a tiny text file that says **which gesture controls which output**.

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

In plain English:

- snap → toggle output 0 (main LED)
- peace → hold output 1 (PEACE LED)
- pinch → toggle output 2 (motor placeholder)
- thumbs up → turn output 3 (red LED) ON and latch it
- thumbs down → turn output 3 (red LED) OFF and latch it

Change this file, and you can change what a gesture does without rewriting the program.

### 4.5 The ESP8266 — the hands

The **ESP8266** is a tiny, cheap computer chip with built-in Wi-Fi. Our board is a **NodeMCU**, which is an ESP8266 plus a USB plug and handy pins.

It does three jobs:

1. Creates its own Wi-Fi network called **GestureGrid**.
2. Runs a tiny web server at **http://192.168.4.1** so phones can open the dashboard.
3. Switches its pins **D1, D2, D5, D6** high or low to turn outputs on/off.

The ESP8266 is not powerful enough to run the camera AI by itself, which is exactly why the laptop does the thinking.

### 4.6 The phone dashboard — the remote

The phone joins the ESP8266's Wi-Fi, opens `http://192.168.4.1`, and enters the PIN.

The page shows the four outputs and lets you turn them on/off without doing a gesture. The dashboard is stored inside the ESP8266 firmware, so **no app needs to be installed**.

---

## 5. The gestures — the cheat sheet

| Gesture         | What you do                                         | What happens                                                           | Which pin? |
| --------------- | --------------------------------------------------- | ---------------------------------------------------------------------- | ---------- |
| **Snap**        | Quick thumb + middle finger snap                    | Toggles the main LED on/off                                            | D1         |
| **Peace**       | Hold index + middle fingers up, other two down      | PEACE LED stays on while you hold it; turns off when you drop the pose | D2         |
| **Pinch**       | Touch thumb and index finger together and hold briefly | Toggles the motor output — **placeholder for now**                  | D5         |
| **Thumbs up**   | Hold thumbs-up for about 0.8 seconds                | Red LED turns ON and **stays on**                                      | D6         |
| **Thumbs down** | Hold thumbs-down for about 0.8 seconds              | Red LED turns OFF and **stays off**                                    | D6         |

### Quick memory trick

- **Snap** = _click_ a light switch → toggle main LED.
- **Peace** = _hold_ the peace sign → PEACE LED is on only while held.
- **Thumbs up / down** = _set_ it ON or OFF → red LED stays latched.
- **Pinch** = reserved for the motor → no physical motor connected yet.

---

## 6. How one gesture becomes one light — Figure 2

```mermaid
flowchart TD
    start(["Camera sees a hand"]) --> q1{"What is the hand doing?"}
    q1 -->|"Quick thumb + middle snap"| snap["SNAP"]
    q1 -->|"Index + middle up, ring + little down"| peace["PEACE"]
    q1 -->|"Thumb up held 0.8s"| up["THUMBS UP"]
    q1 -->|"Thumb down held 0.8s"| down["THUMBS DOWN"]
    q1 -->|"Thumb + index pinch"| pinch["PINCH"]
    snap --> led1["Toggle main LED (D1)"]
    peace --> led2["Hold PEACE LED on (D2)"]
    up --> redon["Red LED ON and latched (D6)"]
    down --> redoff["Red LED OFF and latched (D6)"]
    pinch --> motor["Motor channel (D5) placeholder"]
```

---

## 7. Four gesture stories — with timelines

### 7.1 Snap = a quick click

A snap is fast, so the code looks for a **quick close-then-open movement** between thumb and middle finger.

```mermaid
sequenceDiagram
    participant H as Hand
    participant C as Webcam + MediaPipe
    participant E as Rule engine
    participant L as LED on D1
    H->>C: Thumb and middle finger touch
    C->>E: points show a small gap
    E->>E: arm the snap
    H->>C: fingers move apart quickly
    C->>E: gap opens within 0.35 seconds
    E->>L: SNAP → toggle main LED
    Note over E,L: There is a short cooldown (~0.8s) so one snap does not double-click
```

**Simple words:** _touch → open fast → toggle._ Then wait a moment before the next snap.

### 7.2 Peace = hold to keep on

```mermaid
sequenceDiagram
    participant H as Hand
    participant E as Rule engine
    participant P as Laptop
    participant S as ESP8266
    H->>E: Peace pose appears
    E->>P: held for ~0.25s → PEACE active
    loop every 0.6s while you hold it
        P->>S: "keep PEACE LED ON"
    end
    H->>E: Peace pose disappears
    E->>P: pose released
    P->>S: "release PEACE LED"
    Note over S: Safety timer: if the laptop stops sending, ESP turns a held output off after 2 seconds
```

**Simple words:** _hold peace = light stays on. Drop the pose = light goes off._

That extra safety timer is clever: even if the laptop crashes or Wi-Fi drops, the PEACE LED does not stay stuck on forever.

### 7.3 Thumbs up / down = a latch switch

```mermaid
stateDiagram-v2
    [*] --> RedOff
    RedOff --> RedOn: thumbs up held ~0.8s
    RedOn --> RedOn: lower your hand (still ON)
    RedOn --> RedOff: thumbs down held ~0.8s
    RedOff --> RedOff: lower your hand (still OFF)
```

**Simple words:** thumbs up is like pressing a **latching** button — it stays on after you lower your hand. Thumbs down is the release button.

### 7.4 Pinch = the reserved motor control

A pinch is thumb + index finger touching. The app fires when the pinch is confirmed (two matching frames in a row), not when you release. After a pinch, open your hand before pinching again; a single-frame flicker, an open palm, a fist, or a snap pose will not trigger it. Pinch tolerances are a little looser for smaller, farther hands, and keeping your hand near the center of the camera view gives the best distance range. In the config it points to channel 2, which is the optional motor output.

Right now **no motor is connected**. So pinching only changes the motor channel on the screen/dashboard. Nothing physical spins. The D5 pin has a 1 kΩ resistor waiting for the future motor stage.

---

## 8. Hardware — what is wired where? — Figure 3

![GestureGrid wiring diagram](wiring.png)

_Figure 3: the new wiring diagram. The top half is the current demo. The bottom dashed box is the optional future motor stage._

### Current demo wiring in one line each

```text
D1  ── 330 Ω resistor ── LED long leg ── LED short leg ── GND     main LED (snap)
D2  ── 330 Ω resistor ── LED long leg ── LED short leg ── GND     PEACE LED (peace hold)
D6  ── 330 Ω resistor ── red LED long leg ── short leg ── GND     red LED (thumbs)
D5  ── 1 kΩ resistor ── open end                                  motor placeholder
GND ──────────────────────────────────────────────────────────── common ground
USB ── powers the NodeMCU
```

**Pin names are just labels.** On the NodeMCU board:

| Board label | Chip pin | What it does here              |
| ----------- | -------- | ------------------------------ |
| D1          | GPIO5    | Main LED signal                |
| D2          | GPIO4    | PEACE LED signal               |
| D5          | GPIO14   | Motor placeholder              |
| D6          | GPIO12   | Red LED signal                 |
| GND         | Ground   | Shared 0 V return for all LEDs |

**Avoid D3 and D4 for add-ons:** those pins affect whether the ESP8266 boots up properly. D6 (and D7) are safer choices for extra outputs.

### Which LED leg is which?

- **Long leg = anode (+)** → goes toward the resistor → goes to the NodeMCU pin.
- **Short leg = cathode (−)** → goes to **GND**.
- If it is backwards, the LED simply does not light up. Flip it around (power off first).

### Why 330 Ω for LEDs?

An LED can let too much current flow if connected straight to a pin. Too much current can damage the LED or the ESP8266 pin. A 330 Ω resistor is like a **speed limit for electricity** — it keeps the current small and safe.

### Why 1 kΩ on D5?

That resistor was placed as the **base resistor** for the future motor stage. For now its other end is open (not connected to a motor). Do not connect a motor directly to D5!

---

## 9. The motor question — why the motor is not connected yet

A motor is not like an LED. A small motor can need **hundreds of milliamps** to start, and an ESP8266 pin can safely give only about **12 milliamps**. Also, motor coils create a voltage spike when they switch off.

So a safe motor stage needs **three extra things**:

1. **NPN transistor** (like 2N2222 or S8050) — acts like a strong switch controlled by the weak ESP8266 pin.
2. **Flyback diode** (1N4007) — protects the circuit from the motor's voltage spike when it stops.
3. **Separate supply** (5 V or 9 V, rated for your motor) — provides the motor's power; its ground joins the NodeMCU ground.

The 1 kΩ resistor already on D5 becomes the transistor's **base resistor**.

**What to say if a teacher asks "why doesn't the motor spin?":**

> "We intentionally left the motor output as a placeholder. The ESP8266 pin cannot drive a motor directly, so the complete version needs an NPN transistor, a flyback diode, and a separate power supply. Three LEDs work right now."

**Demo safety:** keep the motor disconnected, keep the 1 kΩ resistor as the open placeholder, and do not put 9 V into the NodeMCU.

---

## 10. How does the phone dashboard work? — Figure 4

```mermaid
flowchart LR
    laptop["Laptop<br/>Python sends commands"] -->|"Wi-Fi + PIN"| esp["ESP8266<br/>Wi-Fi name: GestureGrid<br/>IP: 192.168.4.1"]
    phone["Phone browser<br/>http://192.168.4.1"] -->|"Wi-Fi + PIN"| esp
    esp --> leds["LEDs D1, D2, D6"]
```

1. The ESP8266 creates its **own Wi-Fi network** named `GestureGrid`.
2. The laptop and the phone both join that network.
3. The phone opens `http://192.168.4.1`. The ESP8266 serves the dashboard page.
4. The dashboard asks for the PIN and sends it with each command.
5. **No router and no internet are required.**

**Default demo values** (change these before using it in the real world):

- Wi-Fi name: `GestureGrid`
- Wi-Fi password: `ESPSmartHome`
- Dashboard: `http://192.168.4.1`
- PIN: `2468`

### How does the ESP know what to switch?

The laptop sends simple HTTP requests to the ESP8266, like:

```text
POST /api/toggle?ch=0      → toggle main LED
POST /api/set?ch=1&v=h     → hold PEACE LED on (auto-off after 2 seconds)
POST /api/set?ch=3&v=1     → set red LED ON
POST /api/set?ch=3&v=0     → set red LED OFF
```

The request includes an `X-Pin` header. Wrong pin five times in a row = 30-second lockout.

---

## 11. "Is this AI?" — the honest answer

**Partly, yes — but it is not ChatGPT and it is not magic.**

There are two layers:

1. **MediaPipe (pretrained model):** a ready-made AI/computer-vision model finds the 21 hand points and names some hand poses.
2. **Our rule engine (normal code):** simple math and timing rules decide "that was a snap" or "that is a peace sign".

There is also an **optional tiny custom model** (`Brain`) that can learn extra poses from your own examples. But the default demo works with just rules + MediaPipe.

**Simple answer for a teacher:**

> "MediaPipe does the hand detection. Our code does the gesture logic. It all runs locally on the laptop — no cloud, no ChatGPT, no account."

---

## 12. How does it learn new gestures? (optional)

The project includes a guided trainer: `train.py`.

```text
Show hand → hold pose → press SPACE to save example → repeat
```

- You save examples for the label `other` and for one or more custom gestures.
- The trainer needs **15+ examples of `other`** and **15+ examples of at least one gesture** before training.
- A saved trained model is `models/custom.npz`.
- Recognised custom poses can be mapped in `config.json`.

**Simple words:** it is like flashcards. Show enough examples of "this is peace" and "this is not peace", and the tiny model learns the difference.

### What data gets saved?

Everything stays on the laptop:

- `data/peace/peace_001.json`, `data/snap/snap_001.json`, `data/pinch/pinch_001.json` — verified gesture measurements. Each file holds up to **100 entries**, then a new numbered file starts.
- `data/log/run_001.log`, `run_002.log`, ... — plain-text logs of what happened in each run.
- `models/custom.npz` — the trained model, if you train one.

Nothing is uploaded to a cloud service. The `data/` folder is ignored by Git.

---

## 13. Why is it fast enough? (and why does it sometimes lag)

- Webcam: ~30 frames per second.
- MediaPipe: finds the hand and points each frame (tens of milliseconds).
- Rules: tiny math — basically instant.
- ESP8266: local Wi-Fi, very low delay.

Things that make it slower or less accurate:

- Dark room or strong sunlight behind your hand (**backlight** makes the hand dark).
- Hand too far from the camera or out of the frame.
- Very fast movements — the camera can miss the middle of a snap.
- Laptop busy with other apps (CPU load).
- Multiple hands in view — this version only uses **one hand**.

**Fix:** keep your hand well lit, about 30–60 cm from the camera, palm facing the camera, and hold poses clearly.

---

## 14. Teacher Q&A — quick answers

### The basics

**Q1. What is GestureGrid in one sentence?**

> It is a local-first, gesture-controlled smart-light: a webcam and laptop recognise hand gestures, and an ESP8266 switches LEDs over Wi-Fi.

**Q2. What problem does it solve?**

> It lets you control lights without touching anything — useful for accessibility, dirty hands, exhibitions, or contactless control.

**Q3. Why not just use a normal switch?**

> A normal switch is cheaper and simpler. GestureGrid is about exploring touchless human-computer interaction and showing how software, AI, and hardware can work together.

**Q4. Why do you need a laptop?**

> The ESP8266 is too small to run the camera and MediaPipe well. The laptop handles the camera, AI, rules, and data; the ESP8266 just does reliable hardware switching.

**Q5. Why the ESP8266 and not an Arduino Uno?**

> The ESP8266 is cheap and has built-in Wi-Fi. An Uno has no Wi-Fi and weaker computing, so the laptop could not talk to it wirelessly without an extra module.

### The computer vision

**Q6. How does the camera know where my hand is?**

> MediaPipe finds 21 landmarks on the hand — wrist, knuckles, and fingertips. Then our code measures distances and angles between those points.

**Q7. How do you recognise a snap?**

> Code watches the gap between the thumb and middle finger. If it closes and then opens quickly (within ~0.35 s), and finishes in the right spot, it counts as a snap.

**Q8. How do you recognise peace?**

> Index and middle fingers must be extended, ring and little fingers folded, and the pose must stay steady for about a quarter of a second.

**Q9. How do you recognise thumbs up/down?**

> MediaPipe gives the labels `Thumb_Up` / `Thumb_Down`; our code waits until the pose has been held for about 0.8 seconds so accidental flashes are ignored.

**Q10. Is it using AI?**

> Yes — MediaPipe is a pretrained computer-vision model. Our gesture logic is mostly simple rules, plus an optional tiny trained model for custom poses.

**Q11. Does it use the internet or cloud?**

> No. At runtime everything runs on the local ESP8266 Wi-Fi network. The only download was the 8 MB MediaPipe model file, already bundled.

**Q12. What if the lighting changes?**

> MediaPipe is quite robust, but it still struggles in the dark, in strong backlight, or if the hand is too small. We lowered the confidence thresholds to 0.35 to help with dim webcams, and you should keep your hand lit.

**Q13. Why only one hand?**

> One hand is simpler and faster for a demo. Supporting two hands would need more logic to decide which hand owns which output.

### The hardware

**Q14. Why is there a resistor on each LED?**

> To limit current. Without it, too much current could damage the LED or the ESP8266 pin. We use 330 Ω.

**Q15. Why can't the motor connect straight to D5?**

> A motor draws far more current than a pin can supply, and motors create voltage spikes when they stop. A transistor, flyback diode, and separate supply are needed. We left D5 as an open placeholder for safety.

**Q16. What is the 1 kΩ resistor on D5 for?**

> It is the base resistor for the future transistor switch. Right now its other end is open.

**Q17. Why does the PEACE LED turn off by itself?**

> It is a "hold" output. While the laptop sees the pose it keeps refreshing the ESP every 0.6 s. The ESP has a 2-second safety timer: if the laptop stops refreshing, the LED turns off instead of getting stuck on.

**Q18. Why does the red LED stay on after thumbs up?**

> Thumbs up sends a latch command: ON. It stays ON until thumbs down sends OFF. It is not a hold output.

**Q19. Why does pinch do nothing physical?**

> Channel 2 is the optional motor output and no motor is connected in this demo. Pinch only toggles that channel on the screen/dashboard.

**Q20. How is the phone kept safe?**

> The ESP8266 asks for a PIN on every command. Five wrong PIN attempts cause a 30-second lockout. The Wi-Fi is local and has a password. For real use, change the default password and PIN.

### The system and data

**Q21. What happens to the camera pictures?**

> They are processed on the laptop in memory. They are not uploaded or saved as photos.

**Q22. What data is saved?**

> Confirmed gestures save small measurement files under `data/` so you can train better models later. Run logs go in `data/log/`. Everything is local and ignored by Git.

**Q23. Can it work without the ESP8266?**

> Yes. `sim_esp.py` fakes the ESP8266 on localhost, and the OpenCV window still shows the camera and recognition. You just don't get real lights.

**Q24. What are the limitations?**

> It needs a laptop and webcam; it uses one hand; lighting and background matter; local Wi-Fi range is short; the motor stage is not wired yet; and the web dashboard uses plain local HTTP rather than encrypted HTTPS.

**Q25. What did you learn building this?**

> How to connect a camera pipeline to an AI model, turn numbers into decisions, send commands from Python to a microcontroller over Wi-Fi, drive LEDs safely, structure a project with tests and docs, and debug real hardware and lighting problems.

**Q26. What could this be used for in real life?**

> Touchless switches in hospitals or kitchens, accessibility for people with limited mobility, museum or exhibition controls, smart-home scenes, and prototypes for sign-language-inspired interfaces.

**Q27. If a teacher asks something you don't know?**

> Be honest and specific: _"I tested the snap and hold timings, but I haven't measured accuracy across different people yet — that would be the next experiment."_ Teachers like honest limits more than made-up answers.

---

## 15. Common mistakes when explaining it

| Don't say                            | Say instead                                                                           |
| ------------------------------------ | ------------------------------------------------------------------------------------- |
| "The camera plugs into the ESP8266." | "The camera plugs into the laptop. The laptop talks to the ESP8266 over Wi-Fi."       |
| "The phone runs the AI."             | "The phone only opens the dashboard served by the ESP8266."                           |
| "The motor is connected."            | "The motor is an optional future stage; D5 is an open placeholder."                   |
| "It uses ChatGPT / the internet."    | "It uses MediaPipe and local Python code; no cloud or account is needed at runtime."  |
| "It reads my mind."                  | "It measures hand shape and timing from camera frames."                               |
| "It's 100% accurate."                | "It's a prototype that works well with good lighting and clear poses; it has limits." |

---

## 16. The 60-second demo script

1. **Point at the wiring diagram or hardware.** "We have three LEDs: main LED on D1, PEACE LED on D2, red LED on D6. D5 is a placeholder for a future motor."
2. **Show the laptop window.** "The webcam sees my hand; MediaPipe finds 21 points and draws the skeleton. The status says TRACKING."
3. **Snap.** "Snap toggles the main LED."
4. **Hold a peace sign.** "PEACE LED is on while I hold the pose; it turns off when I drop it."
5. **Hold thumbs up.** "Thumbs up turns the red LED on and it stays on." **Hold thumbs down.** "Thumbs down turns it off."
6. **Show the phone dashboard.** "The ESP8266 creates its own Wi-Fi; the phone opens the dashboard at 192.168.4.1 and can control the same outputs."
7. **Close with the big idea.** "Everything runs locally: camera → laptop → ESP8266 → LEDs, with no cloud and no app."

---

## 17. Words explained simply (mini glossary)

| Word                    | Simple meaning                                                                               |
| ----------------------- | -------------------------------------------------------------------------------------------- |
| **Frame**               | One picture from the camera. 30 FPS = 30 pictures per second.                                |
| **Landmark**            | One of the 21 tracked points on a hand.                                                      |
| **Gesture**             | A hand shape or movement we give a name to, like `peace` or `snap`.                          |
| **Rule engine**         | Normal code that checks "is this gesture happening?" using distances and timing.             |
| **Threshold**           | A cut-off number, like "confidence must be above 0.35".                                      |
| **Model**               | A file trained to recognise patterns (MediaPipe's hand model, or our optional custom model). |
| **Confidence**          | How sure the model is, from 0% to 100%.                                                      |
| **GPIO / pin**          | A tiny controllable electrical connection on the board. `D1` is a pin name on the NodeMCU.   |
| **GND / ground**        | The shared 0 V return path. Every LED and the motor supply must share the same ground.       |
| **Resistor**            | A component that limits current. 330 Ω for LEDs; 1 kΩ as transistor base resistor.           |
| **LED anode / cathode** | Long leg = positive side (anode); short leg = negative side (cathode) to GND.                |
| **NPN transistor**      | An electronic switch: a small pin current controls a bigger motor current.                   |
| **Flyback diode**       | A one-way safety valve that absorbs the voltage spike a motor makes when it stops.           |
| **ESP8266 / NodeMCU**   | Cheap Wi-Fi microcontroller board; NodeMCU is a convenient board around the ESP8266 chip.    |
| **Wi-Fi AP**            | The ESP8266 acts like a mini Wi-Fi router, creating the `GestureGrid` network.               |
| **HTTP / API**          | The language devices use to ask each other for things, like `/api/toggle?ch=0`.              |
| **PIN**                 | A short password the dashboard/laptop sends with every command.                              |
| **Toggle**              | Flip a state: ON→OFF or OFF→ON.                                                              |
| **Hold**                | Output stays on only while the gesture is active and refreshed.                              |
| **Latch**               | Output changes once and stays that way until the opposite command arrives.                   |
| **Local-first**         | Works on your own devices and local network without cloud services.                          |
| **Tolerance data**      | Saved measurements of confirmed gestures, used to train a better custom model.               |

---

## 18. Project map — which file does what?

| File / folder               | Simple job                                                       |
| --------------------------- | ---------------------------------------------------------------- |
| `main.py`                   | The main loop: camera → recognizer → engine → ESP8266 + screen   |
| `config.json`               | Gesture → output mapping (the cheat sheet)                       |
| `vision/camera.py`          | Runs the webcam in a background thread so frames stay fresh      |
| `vision/recognizer.py`      | Talks to MediaPipe, returns hand points/gestures, zooms for far hands |
| `vision/engine.py`          | The gesture rules: snap, peace, pinch, thumbs, custom poses      |
| `vision/brain.py`           | Optional tiny model that learns custom poses from saved examples |
| `vision/tolerance.py`       | Saves confirmed gesture measurements into `data/`                |
| `devices/device.py`         | Sends commands to the ESP8266 (or a simulator) over HTTP         |
| `ui.py`                     | The coloured OpenCV window: hand skeleton, status, FPS           |
| `cli.py`                    | Terminal banner/status/events and per-run log files              |
| `train.py`                  | Guided trainer for custom gestures                               |
| `sim_esp.py`                | Fake ESP8266 on `127.0.0.1:8080` for testing without hardware    |
| `firmware/gesturegrid_esp/` | ESP8266 firmware: Wi-Fi, dashboard, API, pin switching           |
| `web/dashboard.html`        | Source of the phone dashboard page                               |
| `wiring.png`                | The wiring diagram                                               |
| `data/`                     | Local saved gesture data and run logs (not committed to Git)     |
| `tests/`                    | Small automatic tests (`python3 run.py test` / `py run.py test`) |
| `run.py`                    | Cross-platform setup and launcher: setup, run, train, sim, test  |
| `run.sh` / `run.bat`         | Short wrappers for macOS-Linux and Windows                        |
| `bootstrap.py`              | Finds the right `.venv` Python on each operating system           |
| `README.md`                 | Full technical documentation                                     |
| `learn.md`                  | This friendly guide                                              |

---

## 19. Command cheat sheet

Run from the project folder. Use `python3 run.py ...` on macOS/Linux and `py run.py ...` on Windows (or `bash run.sh ...` / `run.bat ...`).

```bash
# First-time setup (creates .venv, installs packages, downloads model if missing)
python3 run.py setup          # Windows: py run.py setup

# Start the real demo (ESP8266 at 192.168.4.1, default PIN 2468)
python3 run.py 2468           # Windows: py run.py 2468

# Start without hardware (in two separate terminals)
python3 run.py sim                                  # terminal 1: fake ESP at 127.0.0.1:8080
python3 run.py --esp 127.0.0.1:8080 --pin 2468      # terminal 2: laptop app talks to fake ESP

# Train custom gestures
python3 run.py train          # Windows: py run.py train

# Run the tests
python3 run.py test -v        # Windows: py run.py test -v
```

No activation is needed: `run.py` uses the project `.venv` automatically. The exact `main.py --esp ... --pin ...` form still works on every OS (`python3 main.py --esp 192.168.4.1 --pin 2468`).

**During the demo:**

| Key          | Action                               |
| ------------ | ------------------------------------ |
| `C`          | Switch to the next camera            |
| `X`          | Remove the last auto-learned example |
| `Q` or `Esc` | Quit                                 |

---

## 20. If something goes wrong — 30-second fixes

| Problem                        | Quick fix                                                                                          |
| ------------------------------ | -------------------------------------------------------------------------------------------------- |
| Window says `NO HAND`          | Put your hand fully in the picture, palm toward camera, improve lighting.                          |
| Camera is black / wrong camera | Press `C` to cycle cameras, or start with `--camera 1`.                                            |
| Snap does not trigger          | Make the thumb-middle touch and release quick and clear; keep hand close.                          |
| PEACE LED does not stay on     | Hold the peace sign clearly; keep index + middle up and ring + little folded.                      |
| Red LED does not react         | Hold thumbs up/down about a full second; make sure firmware is flashed and dashboard is refreshed. |
| Phone cannot open dashboard    | Join the ESP8266's `GestureGrid` Wi-Fi first, then open `http://192.168.4.1`.                      |
| ESP not found                  | Check laptop is on the ESP's Wi-Fi; confirm firmware is flashed and board is powered.              |
| Pinch does nothing physical    | Expected — the motor channel is a placeholder; check the dashboard/simulator states instead.       |
| Everything looks slow          | Close heavy apps; make sure your hand is well lit; check camera FPS at top-right.                  |

---

## 21. The five things to remember

1. **It is local-first:** webcam → laptop → ESP8266 → LEDs, with no cloud.
2. **The laptop is the brain:** MediaPipe finds hand points and our code decides the gesture.
3. **The ESP8266 is the switchboard:** it creates Wi-Fi and switches D1, D2, D6.
4. **Gestures:** snap toggles main LED, peace holds PEACE LED, thumbs up/down latches red LED, pinch is the optional motor placeholder.
5. **Safety:** LEDs use 330 Ω resistors; the motor needs a transistor, flyback diode, and separate supply — never connect a motor straight to a pin.

**You've got this. Show the hand, tell the story, and have fun at the demo!**
