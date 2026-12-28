"""Reads the webcam on its own thread and always hands out the newest frame."""

import glob
import os
import shutil
import subprocess
import sys
import threading
import time
import cli
import cv2


def camera_backends(platform=None):
    """Return OpenCV camera backends to try on this OS, best first."""
    platform = sys.platform if platform is None else platform
    if platform.startswith("linux"):
        return [cv2.CAP_V4L2, cv2.CAP_ANY]
    if platform == "darwin":
        backend = getattr(cv2, "CAP_AVFOUNDATION", cv2.CAP_ANY)
        return [backend, cv2.CAP_ANY] if backend != cv2.CAP_ANY else [cv2.CAP_ANY]
    if platform.startswith("win"):
        backends = []
        for name in ("CAP_DSHOW", "CAP_MSMF"):
            backend = getattr(cv2, name, None)
            if (
                backend is not None
                and backend != cv2.CAP_ANY
                and backend not in backends
            ):
                backends.append(backend)
        backends.append(cv2.CAP_ANY)
        return backends
    return [cv2.CAP_ANY]


def camera_indices(index, platform=None):
    """List camera indexes to try, including indexes for the C camera key."""
    platform = sys.platform if platform is None else platform
    if platform.startswith("linux"):
        found = []
        for path in glob.glob("/dev/video*"):
            suffix = os.path.basename(path)[5:]
            if suffix.isdigit():
                found.append(int(suffix))
        if found:
            return sorted(set(found))
    return list(range(max(index + 1, 4)))


class Camera:
    def __init__(self, index=0):
        self.index, self.fps, self.frame, self.stamp = index, 0.0, None, 0.0
        self.wanted = False
        with cli.quiet_native():
            self.cap = self._open()
        self.running = True
        if self.cap is None:
            raise cli.CliError(
                f"Cannot open camera {index}.",
                "Close other apps using the camera, check camera permission, "
                "or try another camera with `--camera 1`.",
            )
        self.size = (int(self.cap.get(3)), int(self.cap.get(4)))
        self.locked = self._steady_rate()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _open(self):
        for backend in camera_backends():
            cap = cv2.VideoCapture(self.index, backend)
            if cap.isOpened():
                self._configure(cap)
                return cap
            cap.release()
        return None

    @staticmethod
    def _configure(cap):
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_FPS, 30)

    def _steady_rate(self):
        """On Linux, stop the camera lowering its frame rate in dim light."""
        if not sys.platform.startswith("linux") or not shutil.which("v4l2-ctl"):
            return False
        device = f"/dev/video{self.index}"
        if not os.path.exists(device):
            return False
        try:
            result = subprocess.run(
                [
                    "v4l2-ctl",
                    "-d",
                    device,
                    "--set-ctrl=exposure_dynamic_framerate=0",
                ],
                capture_output=True,
                timeout=3,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
        return result.returncode == 0

    def _switch(self):
        """Move to the next colour camera (the infrared one is skipped)."""
        found = camera_indices(self.index)
        order = [i for i in found if i > self.index] + [
            i for i in found if i < self.index
        ]
        old = self.index
        if self.cap:
            self.cap.release()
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
            else:  # unplugged or stalled: reopen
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
