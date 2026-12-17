"""Local web page for segue: drop a clip, pick a brand, press Make. Same engine as the command line.

Listens on 127.0.0.1 only, and every request needs the random token in the link segue prints.
"""
import html
import json
import os
import secrets
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from . import brands
from .page import PAGE

SHOWN = (".mp4", ".jpg", ".srt")


def options(pairs):
    return "".join(f'<option value="{html.escape(v)}">{html.escape(label)}</option>' for v, label in pairs)


def page(platforms):
    names = [n for n, _, hidden in brands.all_brands() if not hidden and n != "default"]
    brand_options = options([("", "My default brand")] + [(n, n) for n in names])
    platform_options = options([(p, f"{p} ({fmt})") for p, fmt in platforms.items()])
    return PAGE.replace("{{BRANDS}}", brand_options).replace("{{PLATFORMS}}", platform_options)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def parse(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if not secrets.compare_digest(q.get("t", ""), self.server.token):
            self.reply(403, {"error": "Open the link segue printed in the terminal."})
            return None
        return url.path, q

    def do_GET(self):
        if not (parsed := self.parse()):
            return
        path, _ = parsed
        if path == "/":
            return self.reply(200, page(self.server.platforms).encode(), "text/html; charset=utf-8")
        parts = path.split("/")
        if len(parts) == 4 and parts[1] == "out":
            file = os.path.join(self.server.work, parts[2], "out", os.path.basename(parts[3]))
            if os.path.isfile(file):
                with open(file, "rb") as f:
                    return self.reply(200, f.read(), "video/mp4" if file.endswith(".mp4") else "application/octet-stream")
        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if not (parsed := self.parse()):
            return
        path, q = parsed
        if path != "/make":
            return self.reply(404, {"error": "Not found"})
        if not self.server.busy.acquire(blocking=False):
            return self.reply(409, {"error": "Still making the last video. Try again when it's done."})
        try:
            self.make(q)
        finally:
            self.server.busy.release()

    def receive(self, q):
        job = secrets.token_hex(4)
        folder = os.path.join(self.server.work, job)
        os.makedirs(folder)
        video = os.path.join(folder, os.path.basename(q.get("filename") or "video.mp4"))
        left = int(self.headers["Content-Length"])
        with open(video, "wb") as f:
            while left:
                chunk = self.rfile.read(min(1 << 20, left))
                f.write(chunk)
                left -= len(chunk)
        return job, video, os.path.join(folder, "out")

    def make(self, q):
        job, video, out = self.receive(q)
        argv = ["make", video, "-y", "--out", out, "--platform", q.get("platform") or "linkedin"]
        for flag in ("brand", "title", "name", "role"):
            if q.get(flag):
                argv += [f"--{flag}", q[flag]]
        try:
            self.server.run(argv)
        except SystemExit as e:
            if e.code:
                return self.reply(400, {"error": str(e.code)})
        names = sorted((n for n in os.listdir(out) if n.endswith(SHOWN)), key=lambda n: (not n.endswith(".mp4"), n))
        self.reply(200, {"files": [f"/out/{job}/{quote(n)}?t={self.server.token}" for n in names]})


def serve(run, platforms, port=0, open_browser=True):
    """Serve until Ctrl-C. run(argv) is the command line's main()."""
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.token, server.run, server.platforms = secrets.token_urlsafe(16), run, platforms
    server.busy = threading.Lock()
    with tempfile.TemporaryDirectory(prefix="segue-ui-") as server.work:
        url = f"http://127.0.0.1:{server.server_port}/?t={server.token}"
        print(f"segue is running at {url}\nPress Ctrl-C to stop.", flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")
