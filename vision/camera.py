"""Reads the webcam on its own thread and always hands out the newest frame."""
import glob, shutil, subprocess, sys, threading, time
import cv2

class Camera:
    def __init__(self, index=0):
        self.index, self.fps, self.frame, self.stamp = index, 0.0, None, 0.0
        self.wanted = False
        self.cap, self.running = self._open(), True
        if self.cap is None:
            raise SystemExit(f"Cannot open camera {index}. Close other camera apps.")
        self.size = (int(self.cap.get(3)), int(self.cap.get(4)))
        self.locked = self._steady_rate()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _open(self):
        backend = cv2.CAP_V4L2 if sys.platform.startswith("linux") else cv2.CAP_ANY
        cap = cv2.VideoCapture(self.index, backend)
        if not cap.isOpened():
            return None
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # must come first
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_FPS, 30)
        return cap

    def _steady_rate(self):
        """Stop the camera lowering its frame rate in dim light."""
        if not shutil.which("v4l2-ctl"):
            return False
        cmd = ["v4l2-ctl", "-d", f"/dev/video{self.index}", "--set-ctrl=exposure_dynamic_framerate=0"]
        return subprocess.run(cmd, capture_output=True).returncode == 0

    def _switch(self):
        """Move to the next colour camera (the infrared one is skipped)."""
        found = sorted(int(p[10:]) for p in glob.glob("/dev/video*")) or list(range(4))
        order = [i for i in found if i > self.index] + [i for i in found if i < self.index]
        old = self.index
        self.cap and self.cap.release()
        for i in order + [old]:
            self.index = i
            cap = self._open()
            if cap:
                ok, f = cap.read()
                if ok and (i == old or (f[..., 0] != f[..., 2]).any()):
                    self.cap = cap
                    self.size = (f.shape[1], f.shape[0])
                    self._steady_rate()
                    return
                cap.release()
        self.index, self.cap = old, None

    def _loop(self):
        prev = time.monotonic()
        while self.running:
            if self.wanted:
                self.wanted = False
                self._switch()
            ok, frame = self.cap.read() if self.cap else (False, None)
            now = time.monotonic()
            if ok:
                self.fps = 0.9 * self.fps + 0.1 / max(now - prev, 1e-3)
                self.frame, self.stamp, prev = frame, now, now
            else:                      # unplugged or stalled: reopen
                self.fps = 0.0
                if self.cap:
                    self.cap.release()
                time.sleep(1)
                self.cap = self._open()

    def close(self):
        self.running = False
        self.thread.join(timeout=2)
        if self.cap and not self.thread.is_alive():
            self.cap.release()
