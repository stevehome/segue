import json
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from segue import ui

FAKE = """
import os, sys, time
a = sys.argv[1:]
out = a[a.index("--out") + 1]
if "--brand" in a and a[a.index("--brand") + 1] == "nope":
    sys.exit("No brand called nope.")
if a[0] == "transcribe":
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "clip.words.json"), "w").write('[{"w": "Xqzvb", "s": 0, "e": 1}]')
    sys.exit()
print("Transcribing...", flush=True)
sys.stderr.write("\\r  4x5: 50%"); sys.stderr.flush()
while not os.path.exists(GATE):
    time.sleep(0.02)
os.makedirs(out, exist_ok=True)
for name in ("clip-4x5.mp4", "clip.srt"):
    open(os.path.join(out, name), "wb").write(b"data")
print(" ".join(a))
"""


class Server:
    def __init__(self, base, gate, srv):
        self.base, self.gate, self.srv = base, gate, srv

    def open_gate(self):
        open(self.gate, "w").close()

    def upload(self, data=b"video"):
        return call(f"{self.base}/upload?t=tok&filename=clip.mp4", data)

    def uploaded(self):
        job = json.loads(self.upload()[1])["job"]
        assert self.wait(job)["state"] == "transcribed"
        return job

    def make(self, query="", job=None):
        job = job or self.uploaded()
        return call(f"{self.base}/make?t=tok&job={job}&{query}", b"")

    def status(self, job):
        return json.loads(call(f"{self.base}/status?t=tok&job={job}")[1])

    def finish(self, job):
        self.open_gate()
        return self.wait(job)

    def wait(self, job):
        for _ in range(500):
            if (s := self.status(job))["state"] != "running":
                return s
            time.sleep(0.02)
        pytest.fail("job never finished")


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setattr(ui.brands, "all_brands", lambda: [("acme", "x", False), ("old", "y", True)])
    gate = str(tmp_path / "gate")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ui.Handler)
    srv.token, srv.platforms, srv.jobs = "tok", {"linkedin": "4x5", "reels": "9x16"}, {}
    srv.command, srv.work = [sys.executable, "-c", f"GATE = {gate!r}" + FAKE], str(tmp_path / "work")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    s = Server(f"http://127.0.0.1:{srv.server_port}", gate, srv)
    yield s
    s.open_gate()
    srv.shutdown()


def call(url, data=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data)) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_every_request_needs_the_token(server):
    assert call(server.base + "/")[0] == 403
    assert call(server.base + "/?t=wrong")[0] == 403
    assert call(server.base + "/status?job=x")[0] == 403
    assert call(server.base + "/upload", b"x")[0] == 403
    assert call(server.base + "/make", b"x")[0] == 403


def test_page_lists_visible_brands_and_platforms(server):
    status, body = call(server.base + "/?t=tok")
    page = body.decode()
    assert status == 200 and '<option value="acme">' in page and 'value="old"' not in page
    assert "reels (9x16)" in page and "My default brand" in page


def test_upload_transcribes_and_lists_the_unusual_words(server):
    job = json.loads(server.upload()[1])["job"]
    assert server.wait(job) == {"state": "transcribed", "unusual": ["xqzvb"]}


def test_fixes_and_preview_go_to_the_command(server):
    job = json.loads(server.make("fix=xqzvb=Priya&fix=a=b&preview=1")[1])["job"]
    server.finish(job)
    line = server.srv.jobs[job].message
    assert "--fix xqzvb=Priya --fix a=b" in line and "--preview" in line


def test_making_an_unknown_job_is_not_found(server):
    assert server.make(job="nope")[0] == 404


def test_progress_shows_while_the_job_runs_then_the_files(server):
    job = json.loads(server.make("brand=acme&platform=reels&title=Hi")[1])["job"]
    for _ in range(500):
        if "50%" in (s := server.status(job))["message"]:
            break
        time.sleep(0.02)
    assert s == {"state": "running", "message": "4x5: 50%"}
    done = server.finish(job)
    assert done["state"] == "done"
    assert [f.split("?")[0].split("/")[-1] for f in done["files"]] == ["clip-4x5.mp4", "clip.srt"]


def test_the_command_gets_the_chosen_options(server):
    job = json.loads(server.make("brand=acme&platform=reels&title=Hi")[1])["job"]
    server.finish(job)
    line = server.srv.jobs[job].message
    assert "-y" in line and "--brand acme" in line and "--platform reels" in line
    assert "--title Hi" in line and "--name" not in line


def test_made_files_can_be_downloaded(server):
    job = json.loads(server.make()[1])["job"]
    files = server.finish(job)["files"]
    assert call(server.base + files[0]) == (200, b"data")


def test_a_failed_make_reports_the_message(server):
    job = json.loads(server.make("brand=nope")[1])["job"]
    assert server.finish(job) == {"state": "error", "message": "No brand called nope."}


def test_a_second_make_while_one_runs_is_refused(server):
    job = json.loads(server.make()[1])["job"]
    assert server.upload()[0] == 409
    server.finish(job)
    assert server.upload()[0] == 200


def test_unknown_job_and_outside_files_are_not_found(server):
    assert call(server.base + "/status?t=tok&job=nope")[0] == 404
    assert call(server.base + "/out/abc/..%2F..%2Fsecret?t=tok")[0] == 404
