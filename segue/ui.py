"""Local web page for segue: drop a clip, pick a brand, press Make. Same engine as the command line.

Listens on 127.0.0.1 only, and every request needs the random token in the link segue prints.
"""
import glob
import html
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from . import brands
from . import review
from .page import PAGE

SHOWN = (".mp4", ".jpg", ".srt")


def options(pairs):
    return "".join(f'<option value="{html.escape(v)}">{html.escape(label)}</option>' for v, label in pairs)


def page(platforms):
    names = [n for n, _, hidden in brands.all_brands() if not hidden and n != "default"]
    brand_options = options([("", "My default brand")] + [(n, n) for n in names])
    platform_options = options([(p, f"{p} ({fmt})") for p, fmt in platforms.items()])
    return PAGE.replace("{{BRANDS}}", brand_options).replace("{{PLATFORMS}}", platform_options)


def unusual_words(out):
    with open(glob.glob(os.path.join(out, "*.words.json"))[0], encoding="utf-8") as f:
        return review.unusual(json.load(f))


class Job:
    """One `segue transcribe` or `segue make` running as its own process.

    `message` is the latest line it printed.
    """

    def __init__(self, command, video, out, kind):
        self.video, self.out, self.kind = video, out, kind
        self.message, self.code = "Starting...", None
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
        self.proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        for chunk in iter(lambda: self.proc.stdout.read1(1024), b""):
            for line in re.split(r"[\r\n]+", chunk.decode("utf-8", "replace")):
                if line.strip():
                    self.message = line.strip()
        self.code = self.proc.wait()

    @property
    def running(self):
        return self.code is None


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
        path, q = parsed
        parts = path.split("/")
        if path == "/":
            self.reply(200, page(self.server.platforms).encode(), "text/html; charset=utf-8")
        elif path == "/status":
            self.status(q.get("job"))
        elif len(parts) == 4 and parts[1] == "out":
            self.download(parts[2], parts[3])
        else:
            self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if not (parsed := self.parse()):
            return
        path, q = parsed
        if path not in ("/upload", "/make"):
            return self.reply(404, {"error": "Not found"})
        if any(j.running for j in self.server.jobs.values()):
            return self.reply(409, {"error": "Still working on the last video. Try again when it's done."})
        if path == "/upload":
            self.upload(q)
        else:
            self.make(q)

    def download(self, job, name):
        file = os.path.join(self.server.work, job, "out", os.path.basename(name))
        if not os.path.isfile(file):
            return self.reply(404, {"error": "Not found"})
        with open(file, "rb") as f:
            self.reply(200, f.read(), "video/mp4" if file.endswith(".mp4") else "application/octet-stream")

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

    def upload(self, q):
        """Save the video and transcribe it, so the words can be checked before making."""
        job, video, out = self.receive(q)
        argv = ["transcribe", video, "--out", out]
        self.server.jobs[job] = Job(self.server.command + argv, video, out, "transcribe")
        self.reply(200, {"job": job})

    def make(self, q):
        """Make (or preview) an uploaded video. The job id stays the same; the new job replaces the old."""
        if q.get("job") not in self.server.jobs:
            return self.reply(404, {"error": "Unknown job"})
        old = self.server.jobs[q["job"]]
        argv = ["make", old.video, "-y", "--out", old.out, "--platform", q.get("platform") or "linkedin"]
        for flag in ("brand", "title", "name", "role"):
            if q.get(flag):
                argv += [f"--{flag}", q[flag]]
        if q.get("preview"):
            argv.append("--preview")
        for fix in parse_qs(urlparse(self.path).query).get("fix", []):
            argv += ["--fix", fix]
        self.server.jobs[q["job"]] = Job(self.server.command + argv, old.video, old.out, "make")
        self.reply(200, {"job": q["job"]})

    def status(self, job):
        if job not in self.server.jobs:
            return self.reply(404, {"error": "Unknown job"})
        j = self.server.jobs[job]
        if j.running:
            return self.reply(200, {"state": "running", "message": j.message})
        if j.code:
            return self.reply(200, {"state": "error", "message": j.message})
        if j.kind == "transcribe":
            return self.reply(200, {"state": "transcribed", "unusual": unusual_words(j.out)})
        names = sorted((n for n in os.listdir(j.out) if n.endswith(SHOWN)), key=lambda n: (not n.endswith(".mp4"), n))
        files = [f"/out/{job}/{quote(n)}?t={self.server.token}" for n in names]
        self.reply(200, {"state": "done", "files": files})


def serve(platforms, port=0, open_browser=True, command=(sys.executable, "-m", "segue")):
    """Serve until Ctrl-C. Each video is made by running `command make ...` as its own process."""
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.token, server.platforms, server.command = secrets.token_urlsafe(16), platforms, list(command)
    server.jobs = {}
    with tempfile.TemporaryDirectory(prefix="segue-ui-") as server.work:
        url = f"http://127.0.0.1:{server.server_port}/?t={server.token}"
        print(f"segue is running at {url}\nPress Ctrl-C to stop.", flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")
        finally:
            for job in server.jobs.values():
                if job.running:
                    job.proc.terminate()
