"""Pretend ESP for testing without hardware: python run.py sim"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import cli

HOST, PORT = "127.0.0.1", 8080
states = [0, 0, 0, 0]


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body)

    def api(self):
        if self.headers.get("X-Pin") != "2468":
            return self.reply(401, b"{}")
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            if url.path == "/api/toggle":
                i = int(q["ch"][0])
                states[i] ^= 1
            elif url.path == "/api/set":
                states[int(q["ch"][0])] = int(q["v"][0] != "0")
            elif url.path == "/api/all":
                states[:] = [int(q["on"][0])] * len(states)
        except (KeyError, IndexError, ValueError):
            return self.reply(400, b'{"error":"bad request"}')
        self.reply(200, json.dumps({"states": states, "activeClients": 1}).encode())

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self.api()
        self.reply(
            200,
            (Path(__file__).parent / "web/dashboard.html").read_bytes(),
            "text/html; charset=utf-8",
        )

    do_POST = api

    def log_message(self, *args):
        pass


def main():
    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as error:
        cli.error(
            f"Could not start the local simulator on port {PORT}.",
            f"{error}\nAnother program may already be using that port; close it and try again.",
        )
        return 1
    print(
        f"Simulator running at http://{HOST}:{PORT}  (PIN 2468)\nPress Ctrl+C to stop.",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Simulator stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
