"""End to end: render a 3 s synthetic clip through the real CLI and ffmpeg."""
import glob
import os
import sys
import tempfile

import pytest

from segue import cli
from segue.framing import probe
from segue.render import render
from segue.theme import DEFAULT, merge
from conftest import WORDS


def test_make_renders_video_preview_and_srt(clip, words_file, tmp_path):
    out = tmp_path / "out"
    cli.main([clip, "-y", "--words", words_file, "--focus", "0.5,0.4", "--zoom", "off",
              "--theme", str(tmp_path / "none.json"), "--out", str(out)])
    assert probe(str(out / "clip-4x5.mp4"))[:2] == (1080, 1350)
    assert (out / "clip-preview.jpg").stat().st_size > 0
    assert "Hello there." in (out / "clip.srt").read_text(encoding="utf-8")


@pytest.mark.skipif(sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="needs a folder that refuses writes (not Windows, not root)")
def test_encoder_failure_exits_cleanly_and_removes_temp_files(clip, tmp_path):
    before = set(glob.glob(os.path.join(tempfile.gettempdir(), "segue-*")))
    locked = tmp_path / "locked"
    locked.mkdir(mode=0o555)
    with pytest.raises(SystemExit, match="(?s)ffmpeg failed while encoding:.*Permission denied"):
        render(clip, str(locked / "out.mp4"), merge(DEFAULT, {}), WORDS, focus=(0.5, 0.4), quiet=True)
    assert set(glob.glob(os.path.join(tempfile.gettempdir(), "segue-*"))) == before


def test_verbose_prints_ffmpegs_own_log(clip, tmp_path, capsys):
    render(clip, str(tmp_path / "o.mp4"), merge(DEFAULT, {"zoom": {"mode": "off"}}), WORDS,
           focus=(0.5, 0.4), quiet=True, verbose=True)
    assert "libx264" in capsys.readouterr().err
