"""Steadies the drawn skeleton."""
class Smoother:
    def __init__(self):
        self.p = None

    def __call__(self, pts):
        old = self.p or pts
        self.p = [(px + 0.6 * (x - px), py + 0.6 * (y - py)) for (x, y), (px, py) in zip(pts, old)]
        return self.p
