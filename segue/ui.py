"""Local web page for segue: drop a clip, pick a brand, press Make. Same engine as the command line.

Listens on 127.0.0.1 only, and every request needs the random token in the link segue prints.
"""
import glob
import html
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from . import brands, review, setup, theme
from .page import PAGE

SHOWN = (".mp4", ".jpg", ".srt")


def checkboxes(pairs):
    """One checkbox per platform; the first is ticked."""
    return "".join(f'<label class="check"><input type="checkbox" name="platform" value="{html.escape(v)}"'
                   f'{" checked" if i == 0 else ""}> {html.escape(label)}</label>' for i, (v, label) in enumerate(pairs))


def options(pairs):
    return "".join(f'<option value="{html.escape(v)}">{html.escape(label)}</option>' for v, label in pairs)


def page(platforms):
    names = [n for n, _, hidden in brands.all_brands() if not hidden and n != "default"]
    brand_options = options([("", "My default brand")] + [(n, n) for n in names])
    platform_options = checkboxes([(p, f"{p} ({fmt})") for p, fmt in platforms.items()])
    return PAGE.replace("{{BRANDS}}", brand_options).replace("{{PLATFORMS}}", platform_options)


def saved_folder():
    """Where finished videos are kept: ~/Movies/segue on a Mac, else ~/Videos/segue."""
    return os.path.join(os.path.expanduser("~"), "Movies" if sys.platform == "darwin" else "Videos", "segue")


def finished_files(out):
    """The videos, picture and subtitles in `out`, the video first."""
    return sorted((n for n in os.listdir(out) if n.endswith(SHOWN)), key=lambda n: (not n.endswith(".mp4"), n))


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
        code = self.proc.wait()
        if code == 0 and self.kind == "make":
            try:
                self.keep()
            except OSError as e:
                self.message, code = f"Made the video but couldn't save it to {saved_folder()}: {e}", 1
        self.code = code

    def keep(self):
        """Copy the finished files out of the temporary folder, which goes when segue ui stops."""
        folder = saved_folder()
        os.makedirs(folder, exist_ok=True)
        for name in finished_files(self.out):
            shutil.copy2(os.path.join(self.out, name), folder)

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
        elif path == "/models":
            self.reply(200, {"missing": [f"{label} ({size})" for label, size, *_ in setup.missing()]})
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
        if path == "/brand":
            return self.save_brand(q)
        if path not in ("/upload", "/make", "/setup"):
            return self.reply(404, {"error": "Not found"})
        if any(j.running for j in self.server.jobs.values()):
            return self.reply(409, {"error": "Still working on the last video. Try again when it's done."})
        {"/upload": self.upload, "/make": self.make, "/setup": self.download_models}[path](q)

    def download(self, job, name):
        """Send a made file. Browsers ask for byte ranges to play and seek video, then hang up early."""
        file = os.path.join(self.server.work, job, "out", os.path.basename(name))
        if not os.path.isfile(file):
            return self.reply(404, {"error": "Not found"})
        size = os.path.getsize(file)
        first, last = 0, size - 1
        if m := re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "")):
            start, end = m.groups()
            first, last = (int(start), min(int(end or size - 1), size - 1)) if start else (max(0, size - int(end)), last)
        self.send_response(206 if "Range" in self.headers else 200)
        self.send_header("Content-Type", "video/mp4" if file.endswith(".mp4") else "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(last - first + 1))
        if "Range" in self.headers:
            self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.end_headers()
        try:
            with open(file, "rb") as f:
                f.seek(first)
                left = last - first + 1
                while left and (chunk := f.read(min(1 << 20, left))):
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def receive(self, q):
        job = secrets.token_hex(4)
        folder = os.path.join(self.server.work, job)
        os.makedirs(folder)
        video = os.path.join(folder, os.path.basename(q.get("filename") or "video.mp4"))
        self.save_body(video)
        return job, video, os.path.join(folder, "out")

    def save_body(self, path):
        left = int(self.headers["Content-Length"])
        with open(path, "wb") as f:
            while left:
                chunk = self.rfile.read(min(1 << 20, left))
                f.write(chunk)
                left -= len(chunk)

    def save_brand(self, q):
        """Save a new brand to ~/.config/segue. The body is the logo, or empty."""
        name = (q.get("name") or "").strip()
        path = brands.path_for(name or "")
        if not name or os.path.exists(path):
            self.rfile.read(int(self.headers["Content-Length"]))
            error = "Give the brand a name." if not name else f"A brand called {name} already exists."
            return self.reply(409, {"error": error})
        t = theme.merge(theme.DEFAULT, {"brand": name, "colors": {"accent": theme.norm_hex(q["accent"])},
                                        "end_card": {"headline": q.get("headline", ""), "cta": q.get("cta", "")}})
        if int(self.headers["Content-Length"]):
            logos = os.path.join(self.server.work, "logo-" + secrets.token_hex(4))
            os.makedirs(logos)
            t["logo"] = os.path.join(logos, os.path.basename(q.get("filename") or "logo.png"))
            self.save_body(t["logo"])
        theme.copy_assets(t, path)
        theme.save(t, path)
        self.reply(200, {"brand": os.path.basename(path)[:-5]})

    def download_models(self, q):
        job = secrets.token_hex(4)
        self.server.jobs[job] = Job(self.server.command + ["setup", "-y"], None, None, "setup")
        self.reply(200, {"job": job})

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
        if j.kind == "setup":
            return self.reply(200, {"state": "done", "files": []})
        if j.kind == "transcribe":
            return self.reply(200, {"state": "transcribed", "unusual": unusual_words(j.out)})
        files = [f"/out/{job}/{quote(n)}?t={self.server.token}" for n in finished_files(j.out)]
        self.reply(200, {"state": "done", "files": files, "folder": saved_folder()})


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
