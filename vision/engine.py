"""Turns hand points into gesture events. Rules work at once; a trained model refines them."""

import math


def peace(p):
    reach = lambda tip: math.dist(p[tip], p[0]) / (math.dist(p[tip - 2], p[0]) or 1)
    return (
        reach(8) > 1.2
        and reach(12) > 1.2
        and reach(16) < 1.05
        and reach(20) < 1.05
        and math.dist(p[8], p[12]) > 0.3 * math.dist(p[0], p[9])
    )


class Engine:
    def __init__(self, actions):
        self.actions = actions
        self.held, self.seen_at, self.since = set(), {}, {}
        self.touch = self.armed = None
        self.last_snap = -9
        self.pinch_hot = self.pinch_open = self.pinch_count = 0
        self.pinching = False
        self.pinch_seen = self.pinch_released = -9
        self.streak = {}

    def update(self, p, name, probs, now):
        """Returns a list of events. self.held holds the poses being held."""
        events, poses = [], set()
        if p:
            size = math.dist(p[0], p[9]) or 1
            gap, index, land = (
                math.dist(p[a], p[b]) / size for a, b in ((4, 12), (4, 8), (12, 2))
            )
            sure_not = (
                probs.get("other", 0) > 0.9
            )  # trained model says nothing happened
            # snap: contact can be a single camera frame, so arm immediately
            hit = False
            if gap < 0.36:
                self.touch = self.touch or now
                self.armed = now
            else:
                self.touch = None
                if (
                    self.armed
                    and now - self.armed < 0.35
                    and gap > 0.50
                    and land < 0.78
                ):
                    hit, self.armed = not sure_not, None
            self.streak["snap"] = (
                self.streak.get("snap", 0) + 1 if probs.get("snap", 0) > 0.92 else 0
            )
            if (hit or self.streak["snap"] == 2) and now - self.last_snap > 0.8:
                self.last_snap, self.pinch_count = now, 0
                events.append("snap")
            # pinch: thumb and index tips close while the index stays out of the palm
            # (small tolerances help smaller/farther hands; still needs 2 frames)
            pinch_shape = (
                not sure_not
                and index < 0.34
                and gap > 0.42
                and gap - index > 0.16
                and math.dist(p[8], p[0]) / size > 0.95
            )
            if self.pinching:
                self.pinch_hot = 0
                self.pinch_open = self.pinch_open + 1 if index > 0.46 else 0
                self.pinch_seen = now
                if self.pinch_open >= 2:
                    self.pinching, self.pinch_open = False, 0
                    self.pinch_released = now
            elif pinch_shape:
                self.pinch_open = 0
                self.pinch_hot += 1
                if self.pinch_hot >= 2:
                    self.pinching, self.pinch_hot = True, 0
                    self.pinch_seen = now
                    if "pinch2" not in self.actions:
                        events.append("pinch1")
                    else:
                        self.pinch_count += 1
                        if self.pinch_count >= 2:
                            events.append("pinch2")
                            self.pinch_count = 0
            else:
                self.pinch_hot = self.pinch_open = 0
            # held poses
            if peace(p) and not sure_not:
                poses.add("peace")
            if name in ("Thumb_Up", "Thumb_Down"):
                poses.add("thumbup" if name == "Thumb_Up" else "thumbdown")
            poses |= {
                n
                for n, v in probs.items()
                if v > 0.9 and n not in ("other", "snap", "pinch")
            }
        else:
            self.touch = None
            self.pinch_hot = self.pinch_open = 0
            if self.pinching and now - self.pinch_seen > 0.25:
                self.pinching = False
                self.pinch_released = now
            if self.armed is not None and now - self.armed > 0.35:
                self.armed = None
        if (
            "pinch2" in self.actions
            and self.pinch_count == 1
            and not self.pinching
            and now - self.pinch_released > 0.6
        ):
            events.append("pinch1")
            self.pinch_count = 0
        for n in poses:
            self.seen_at[n] = now
            self.since.setdefault(n, now)
            if n not in self.held and now - self.since[n] > (
                0.8 if n.startswith(("thumb", "pose")) else 0.25
            ):
                self.held.add(n)
                events.append(n)
        for n in list(self.since):
            if now - self.seen_at[n] > 0.35:
                del self.since[n]
                self.held.discard(n)
        return events
