import json, queue, threading, time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

class Board:
    def __init__(self, esp, pin, count):
        self.url, self.pin = f"http://{esp}" if esp else None, pin
        self.states, self.error = [False] * count, "CONNECTING" if esp else ""
        self.jobs = queue.Queue()
        if esp:
            threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        while True:
            try:
                path = self.jobs.get(timeout=2)
            except queue.Empty:
                path = "status"
            try:
                req = Request(f"{self.url}/api/{path}", headers={"X-Pin": self.pin},
                              method="GET" if path == "status" else "POST")
                with urlopen(req, timeout=2) as r:
                    self.states = [bool(v) for v in json.load(r)["states"]]
                self.error = ""
            except HTTPError:
                self.error = "WRONG PIN / LOCKED"
                time.sleep(5)
            except (OSError, ValueError, KeyError):
                self.error = "ESP OFFLINE"

    def do(self, action, ch=0):
        """action: toggle, on, off, hold, release or all"""
        if self.url:
            path = {"toggle": f"toggle?ch={ch}", "all": f"all?on={ch}"}.get(action)
            self.jobs.put(path or f"set?ch={ch}&v={ {'on': 1, 'off': 0, 'hold': 'h', 'release': 0}[action]}")
        elif action == "all":
            self.states = [bool(ch)] * len(self.states)
        else:
            self.states[ch] = not self.states[ch] if action == "toggle" else action in ("on", "hold")
