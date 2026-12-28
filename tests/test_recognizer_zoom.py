import unittest

import numpy as np

from vision.recognizer import Recognizer, center_crop


class Point:
    def __init__(self, x, y, z=0.0):
        self.x, self.y, self.z = x, y, z


class Category:
    def __init__(self, name="Open_Palm", score=0.9):
        self.category_name, self.score = name, score


class Result:
    def __init__(self, points=None, world=None, label="Open_Palm"):
        if points is None:
            self.hand_landmarks, self.hand_world_landmarks, self.gestures = [], [], []
        else:
            world = world or [(x, y, 0.0) for x, y in points]
            self.hand_landmarks = [[Point(x, y) for x, y in points]]
            self.hand_world_landmarks = [[Point(x, y, z) for x, y, z in world]]
            self.gestures = [[Category(label)]]


class FakeRecognizer(Recognizer):
    """Runs Recognizer.read without loading MediaPipe or a model."""

    def __init__(self, results):
        self.results = list(results)
        self.inputs = []
        self.world = []
        self.zoom_first = False
        self.last = -1

    def _infer(self, frame):
        self.inputs.append(frame.shape[:2])
        self.last += 1
        return self.results.pop(0)


class ZoomTests(unittest.TestCase):
    def test_center_crop_is_centered_half_frame(self):
        self.assertEqual(center_crop(1280, 720), (320, 180, 640, 360))
        self.assertEqual(center_crop(640, 480), (160, 120, 320, 240))

    def test_primary_detection_maps_points_to_full_frame(self):
        rec = FakeRecognizer([Result([(0.5, 0.25)])])
        hands = rec.read(np.zeros((720, 1280, 3), np.uint8))
        self.assertEqual(len(rec.inputs), 1)
        self.assertEqual(hands[0][2], [(640.0, 180.0)])
        self.assertEqual(rec.last, 0)

    def test_zoom_fallback_finds_small_centered_hand_and_maps_it_back(self):
        rec = FakeRecognizer(
            [
                Result(),  # full frame: hand too small to detect
                Result([(0.25, 0.25)], [(0.0, 0.0, 0.0)], "Open_Palm"),
            ]
        )
        frame = np.zeros((720, 1280, 3), np.uint8)
        hands = rec.read(frame)
        self.assertEqual(rec.inputs, [(360, 640), (360, 640)])
        self.assertEqual(hands[0][0], "Open_Palm")
        self.assertEqual(hands[0][2], [(480.0, 270.0)])
        self.assertEqual(rec.world, [[(0.0, 0.0, 0.0)]])

    def test_zoom_stays_active_while_hand_is_far(self):
        rec = FakeRecognizer(
            [
                Result(),
                Result([(0.5, 0.5)]),
                Result([(0.55, 0.55)]),
                Result([(0.60, 0.60)]),
            ]
        )
        frame = np.zeros((720, 1280, 3), np.uint8)
        rec.read(frame)
        rec.read(frame)
        rec.read(frame)
        # First frame tried full then zoom; next frames use zoom directly.
        self.assertEqual(rec.inputs, [(360, 640), (360, 640), (360, 640), (360, 640)])

    def test_switch_back_to_full_frame_when_hand_leaves_zoom_area(self):
        rec = FakeRecognizer(
            [
                Result(),  # full miss
                Result([(0.5, 0.5)]),  # zoom hit -> zoom mode
                Result(),  # zoom miss
                Result([(0.1, 0.1)]),  # full hit -> back to full mode
                Result([(0.15, 0.15)]),  # full hit again
            ]
        )
        frame = np.zeros((720, 1280, 3), np.uint8)
        rec.read(frame)
        rec.read(frame)
        hands = rec.read(frame)
        self.assertEqual(hands[0][0], "Open_Palm")
        self.assertEqual(hands[0][2], [(192.0, 108.0)])
        self.assertEqual(len(rec.inputs), 5)

    def test_both_passes_missing_returns_empty(self):
        rec = FakeRecognizer([Result(), Result()])
        frame = np.zeros((720, 1280, 3), np.uint8)
        self.assertEqual(rec.read(frame), [])
        self.assertEqual(rec.world, [])


if __name__ == "__main__":
    unittest.main()
