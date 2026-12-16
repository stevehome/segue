import sys

import pytest

from segue import ffmpeg as FF


@pytest.fixture
def path_ffmpeg(monkeypatch):
    """No env var, no bundled build: only an ffmpeg on the PATH."""
    monkeypatch.delenv("SEGUE_FFMPEG", raising=False)
    monkeypatch.setattr(FF, "bundled", lambda: None)
    monkeypatch.setattr(FF.shutil, "which", lambda name: "/usr/bin/ffmpeg")


def test_the_env_var_wins_over_everything(monkeypatch):
    monkeypatch.setenv("SEGUE_FFMPEG", "/somewhere/ffmpeg")
    monkeypatch.setattr(FF, "bundled", lambda: "/bundled/ffmpeg")
    assert FF.exe() == "/somewhere/ffmpeg"


def test_the_bundled_build_beats_the_path(monkeypatch):
    monkeypatch.delenv("SEGUE_FFMPEG", raising=False)
    monkeypatch.setattr(FF, "bundled", lambda: "/bundled/ffmpeg")
    monkeypatch.setattr(FF.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    assert FF.exe() == "/bundled/ffmpeg"


def test_the_path_is_used_when_nothing_is_bundled(path_ffmpeg):
    assert FF.exe() == "/usr/bin/ffmpeg"


def test_found_is_none_when_there_is_no_ffmpeg(monkeypatch, path_ffmpeg):
    monkeypatch.setattr(FF.shutil, "which", lambda name: None)
    assert FF.found() is None


def test_a_bundled_ffmpeg_exists_and_runs():
    import subprocess
    path = FF.bundled()
    assert path and "ffmpeg version" in subprocess.run([path, "-version"], capture_output=True, text=True).stdout


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in is a shell script")
def test_the_env_var_decides_which_ffmpeg_runs(clip, tmp_path, monkeypatch):
    """A stand-in ffmpeg that logs its use proves segue ran the one it was told to."""
    log = tmp_path / "used.txt"
    fake = tmp_path / "fake-ffmpeg"
    fake.write_text(f"#!/bin/sh\necho used >> {log}\nexec '{FF.exe()}' \"$@\"\n")
    fake.chmod(0o755)
    monkeypatch.setenv("SEGUE_FFMPEG", str(fake))
    from segue import framing
    assert framing.probe(clip)[:2] == (640, 360)
    assert log.read_text().strip() == "used"
