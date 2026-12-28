#!/usr/bin/env bash
# First time (with internet): bash run.sh setup     Then: bash run.sh [PIN]
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv || exit 1; fi
source .venv/bin/activate
python3 -c "import cv2, mediapipe" 2>/dev/null || pip install -r requirements.txt || exit 1
M=models/gesture_recognizer.task
[ -s $M ] || { mkdir -p models; wget -O $M https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/latest/gesture_recognizer.task || { rm -f $M; exit 1; }; }
[ "$1" = setup ] && { echo "Setup done."; exit 0; }
python3 main.py --esp 192.168.4.1 --pin "${1:-2468}" "${@:2}" 2> >(grep -vE "^(INFO|WARNING)|Corrupt JPEG|XDG_SESSION" >&2)
