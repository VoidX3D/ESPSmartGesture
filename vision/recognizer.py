import time
from pathlib import Path

import cli

with cli.quiet_native():
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision

MODEL = Path(__file__).resolve().parents[1] / "models" / "gesture_recognizer.task"


def center_crop(width, height):
    """Return x, y, w, h for the middle half of a frame."""
    cw, ch = max(1, width // 2), max(1, height // 2)
    return (width - cw) // 2, (height - ch) // 2, cw, ch


class Recognizer:
    def __init__(self, hands=2):
        self.zoom_first = False
        if not MODEL.exists():
            raise cli.CliError(
                "Gesture model not found.",
                f"Expected it at: {MODEL}\n"
                "Run `python run.py setup` to download the model.",
            )
        try:
            with cli.quiet_native():
                self.model = vision.GestureRecognizer.create_from_options(
                    vision.GestureRecognizerOptions(
                        base_options=python.BaseOptions(
                            model_asset_buffer=MODEL.read_bytes()
                        ),
                        running_mode=vision.RunningMode.VIDEO,
                        num_hands=hands,
                        min_hand_detection_confidence=0.35,
                        min_hand_presence_confidence=0.35,
                        min_tracking_confidence=0.35,
                    )
                )
        except Exception as error:
            raise cli.CliError(
                "Could not load the hand-tracking model.",
                f"{type(error).__name__}: {error}\n"
                "Run `python run.py setup` to reinstall dependencies or download the model again.",
            ) from error
        self.start, self.last = time.monotonic(), -1

    @staticmethod
    def _shrink(frame):
        h, w = frame.shape[:2]
        if w > 640:
            return cv2.resize(frame, (640, max(1, h * 640 // w)))
        return frame

    @staticmethod
    def _found(result):
        return bool(result.hand_landmarks and result.gestures)

    def _infer(self, frame):
        image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB),
        )
        self.last = max(int((time.monotonic() - self.start) * 1000), self.last + 1)
        return self.model.recognize_for_video(image, self.last)

    def _parse(self, result, width, height, x0=0, y0=0):
        self.world = [
            [(p.x, p.y, p.z) for p in hand]
            for hand in result.hand_world_landmarks
        ]
        return [
            (
                g[0].category_name,
                g[0].score,
                [(p.x * width + x0, p.y * height + y0) for p in pts],
            )
            for g, pts in zip(result.gestures, result.hand_landmarks)
        ]

    def read(self, frame):
        """Returns [(label, score, [(x, y), ...]), ...], one per hand.

        If the full frame misses a hand (e.g. the hand is far from the camera),
        retry on the middle half of the frame, enlarged to the same model input
        size. Keep using the zoomed view until it loses the hand.
        """
        h, w = frame.shape[:2]
        if self.zoom_first:
            x0, y0, cw, ch = center_crop(w, h)
            crop = frame[y0 : y0 + ch, x0 : x0 + cw]
            result = self._infer(self._shrink(crop))
            if self._found(result):
                return self._parse(result, cw, ch, x0, y0)
            result = self._infer(self._shrink(frame))
            if self._found(result):
                self.zoom_first = False
                return self._parse(result, w, h)
            self.world = []
            return []
        result = self._infer(self._shrink(frame))
        if self._found(result):
            return self._parse(result, w, h)
        x0, y0, cw, ch = center_crop(w, h)
        crop = frame[y0 : y0 + ch, x0 : x0 + cw]
        result = self._infer(self._shrink(crop))
        if self._found(result):
            self.zoom_first = True
            return self._parse(result, cw, ch, x0, y0)
        self.world = []
        return []

    def close(self):
        self.model.close()
