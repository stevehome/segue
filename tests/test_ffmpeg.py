import sys

import pytest

from segue import ffmpeg as FF


def test_the_env_var_wins_over_the_path(monkeypatch):
    monkeypatch.setenv("SEGUE_FFMPEG", "/somewhere/ffmpeg")
    monkeypatch.setattr(FF.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    assert FF.exe() == "/somewhere/ffmpeg"


def test_the_path_is_used_without_the_env_var(monkeypatch):
    monkeypatch.delenv("SEGUE_FFMPEG", raising=False)
    monkeypatch.setattr(FF.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    assert FF.exe() == "/usr/bin/ffmpeg"


def test_found_is_none_when_there_is_no_ffmpeg(monkeypatch):
    monkeypatch.delenv("SEGUE_FFMPEG", raising=False)
    monkeypatch.setattr(FF.shutil, "which", lambda name: None)
    assert FF.found() is None


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in is a shell script")
def test_the_env_var_decides_which_ffmpeg_runs(clip, tmp_path, monkeypatch):
    """A stand-in ffmpeg that logs its use proves segue ran the one it was told to."""
    log = tmp_path / "used.txt"
    fake = tmp_path / "fake-ffmpeg"
    fake.write_text(f"#!/bin/sh\necho used >> {log}\nexec ffmpeg \"$@\"\n")
    fake.chmod(0o755)
    monkeypatch.setenv("SEGUE_FFMPEG", str(fake))
    from segue import framing
    assert framing.probe(clip)[:2] == (640, 360)
    assert log.read_text().strip() == "used"
