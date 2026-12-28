import unittest

from vision.engine import Engine


def hand(index=0.10, gap=0.80, d80=1.20, land=1.20):
    """Synthetic 21-point hand with exact normalized pinch measurements."""
    points = [(0.0, 0.0, 0.0)] * 21
    points[0] = (0.0, 0.0, 0.0)
    points[9] = (0.0, 0.0, 1.0)
    points[8] = (0.0, 0.0, d80)
    points[4] = (index, 0.0, d80)
    points[12] = (index, gap, d80)
    points[2] = (index, gap + land, d80)
    points[14] = (0.0, 0.0, 1.0)
    points[16] = (0.0, 0.0, 2.0)
    points[18] = (0.0, 0.0, 1.0)
    points[20] = (0.0, 0.0, 3.0)
    return points


PINCH = hand()
OPEN = hand(index=0.66, gap=0.90, land=1.20)
FIST = hand(index=0.08, gap=0.25, d80=0.75, land=0.30)
SNAP = hand(index=0.45, gap=0.20, d80=1.20, land=0.50)


class PinchTests(unittest.TestCase):
    def setUp(self):
        self.actions = {"pinch1": ["toggle", 2]}

    def feed(self, frames, actions=None, start=0.0, dt=1 / 30):
        engine = Engine(actions or self.actions)
        events = []
        now = start
        for points in frames:
            events.append((now, engine.update(points, None, {}, now)))
            now += dt
        return engine, events

    def test_single_pinch_glitch_on_open_palm_never_clicks(self):
        _, events = self.feed([OPEN, OPEN, PINCH, OPEN, OPEN, OPEN, OPEN, OPEN])
        self.assertEqual([e for _, out in events for e in out], [])

    def test_pinch_fires_on_contact_not_release(self):
        _, events = self.feed([OPEN, OPEN, PINCH, PINCH, PINCH, OPEN, OPEN])
        self.assertEqual(events[3][1], ["pinch1"])
        self.assertEqual([e for _, out in events for e in out], ["pinch1"])

    def test_holding_pinch_does_not_repeat_until_reopened(self):
        frames = [OPEN, OPEN] + [PINCH] * 10 + [OPEN, OPEN] + [PINCH] * 3 + [OPEN, OPEN]
        _, events = self.feed(frames)
        fired = [i for i, (_, out) in enumerate(events) if "pinch1" in out]
        self.assertEqual(len(fired), 2)
        self.assertEqual(fired[0], 3)
        self.assertEqual(fired[1], 15)

    def test_open_palm_never_triggers_pinch(self):
        for _ in range(3):
            _, events = self.feed([OPEN] * 60)
            self.assertEqual([e for _, out in events for e in out], [])

    def test_fist_and_snap_never_trigger_pinch(self):
        for pose in (FIST, SNAP):
            _, events = self.feed([OPEN, OPEN, pose, pose, pose, pose, OPEN, OPEN])
            self.assertEqual([e for _, out in events for e in out], [])

    def test_pinch2_waits_for_two_pinches_then_emits_once(self):
        frames = (
            [OPEN, OPEN, PINCH, PINCH] + [OPEN, OPEN] + [PINCH, PINCH] + [OPEN, OPEN]
        )
        actions = {"pinch1": ["toggle", 2], "pinch2": ["toggle", 2]}
        _, events = self.feed(frames, actions)
        fired = [(round(now, 6), out) for now, out in events if out]
        self.assertEqual(fired, [(round(7 / 30, 6), ["pinch2"])])

    def test_single_pinch2_config_times_out_to_pinch1(self):
        frames = [OPEN, OPEN, PINCH, PINCH] + [OPEN, OPEN] + [OPEN] * 30
        actions = {"pinch1": ["toggle", 2], "pinch2": ["toggle", 2]}
        engine, events = self.feed(frames, actions, dt=0.05)
        fired = [(round(now, 2), out) for now, out in events if out]
        self.assertEqual(len(fired), 1)
        self.assertEqual(fired[0][1], ["pinch1"])
        self.assertGreater(fired[0][0], 0.5)

    def test_dropping_hand_after_pinch_allows_a_new_pinch(self):
        frames = [OPEN, OPEN, PINCH, PINCH] + [None] * 10 + [PINCH, PINCH]
        _, events = self.feed(frames)
        fired = [out for _, out in events if out]
        self.assertEqual(fired, [["pinch1"], ["pinch1"]])

    def test_brief_hand_dropout_does_not_double_click(self):
        frames = [OPEN, OPEN, PINCH, PINCH, None, PINCH, PINCH, PINCH]
        _, events = self.feed(frames)
        fired = [out for _, out in events if out]
        self.assertEqual(fired, [["pinch1"]])

    def test_noisy_far_pinch_is_detected(self):
        # Smaller/farther hands give noisier landmarks: allow slightly looser
        # contact measurements, still requiring a stable two-frame pinch.
        far_pinch = hand(index=0.31, gap=0.52, d80=1.03, land=1.0)
        frames = [OPEN, OPEN, far_pinch, far_pinch, far_pinch, OPEN, OPEN]
        _, events = self.feed(frames)
        fired = [(i, out) for i, (_, out) in enumerate(events) if out]
        self.assertEqual(fired, [(3, ["pinch1"])])

    def test_curved_open_palm_at_distance_never_triggers_pinch(self):
        curved_open = hand(index=0.40, gap=0.80, d80=1.50, land=1.2)
        _, events = self.feed([OPEN, OPEN] + [curved_open] * 30 + [OPEN, OPEN])
        self.assertEqual([e for _, out in events for e in out], [])

    def test_loose_fist_is_not_a_pinch(self):
        loose_fist = hand(index=0.20, gap=0.45, d80=0.94, land=0.4)
        _, events = self.feed([OPEN, OPEN] + [loose_fist] * 30 + [OPEN, OPEN])
        self.assertEqual([e for _, out in events for e in out], [])


if __name__ == "__main__":
    unittest.main()
