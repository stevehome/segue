import json
import os
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from segue import ui


@pytest.fixture
def server(tmp_path, monkeypatch):
    """A real server on a free port; `run` is a fake that records its argv and writes a video."""
    monkeypatch.setattr(ui.brands, "all_brands", lambda: [("acme", "x", False), ("old", "y", True)])
    argvs = []

    def run(argv):
        argvs.append(argv)
        if "--brand" in argv and argv[argv.index("--brand") + 1] == "nope":
            raise SystemExit("No brand called nope.")
        out = argv[argv.index("--out") + 1]
        os.makedirs(out)
        for name in ("clip-4x5.mp4", "clip.srt", "clip.words.json"):
            open(os.path.join(out, name), "wb").write(b"data")

    srv = ThreadingHTTPServer(("127.0.0.1", 0), ui.Handler)
    srv.token, srv.run, srv.platforms = "tok", run, {"linkedin": "4x5", "reels": "9x16"}
    srv.busy, srv.work = threading.Lock(), str(tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}", argvs, srv
    srv.shutdown()


def call(url, data=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data)) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_every_request_needs_the_token(server):
    base, *_ = server
    assert call(base + "/")[0] == 403
    assert call(base + "/?t=wrong")[0] == 403
    assert call(base + "/make", b"x")[0] == 403


def test_page_lists_visible_brands_and_platforms(server):
    base, *_ = server
    status, body = call(base + "/?t=tok")
    page = body.decode()
    assert status == 200 and '<option value="acme">' in page and "old" not in page
    assert "reels (9x16)" in page and "My default brand" in page


def test_make_runs_the_command_and_lists_the_useful_files(server):
    base, argvs, _ = server
    status, body = call(base + "/make?t=tok&filename=clip.mp4&brand=acme&platform=reels&title=Hi", b"video")
    files = json.loads(body)["files"]
    assert status == 200 and [f.split("?")[0].split("/")[-1] for f in files] == ["clip-4x5.mp4", "clip.srt"]
    argv = argvs[0]
    assert argv[0] == "make" and "-y" in argv
    assert argv[argv.index("--brand") + 1] == "acme" and argv[argv.index("--platform") + 1] == "reels"
    assert argv[argv.index("--title") + 1] == "Hi" and "--name" not in argv


def test_made_files_can_be_downloaded(server):
    base, *_ = server
    files = json.loads(call(base + "/make?t=tok&filename=clip.mp4", b"video")[1])["files"]
    assert call(base + files[0]) == (200, b"data")


def test_a_failed_make_returns_the_message(server):
    base, *_ = server
    status, body = call(base + "/make?t=tok&filename=clip.mp4&brand=nope", b"video")
    assert status == 400 and json.loads(body)["error"] == "No brand called nope."


def test_files_outside_a_job_folder_are_not_served(server):
    base, *_ = server
    assert call(base + "/out/abc/..%2F..%2Fsecret?t=tok")[0] == 404


def test_a_second_make_while_busy_is_refused(server):
    base, _, srv = server
    srv.busy.acquire()
    assert call(base + "/make?t=tok&filename=a.mp4", b"v")[0] == 409
    srv.busy.release()
