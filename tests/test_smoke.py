"""End to end: render a 3 s synthetic clip through the real CLI and ffmpeg."""
import json
import shutil
import subprocess

import pytest

from segue import cli
from segue.framing import probe

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")

WORDS = [{"w": "Hello", "s": 0.2, "e": 0.5}, {"w": "there.", "s": 0.6, "e": 1.0},
         {"w": "Smoke", "s": 1.2, "e": 1.6}, {"w": "test.", "s": 1.7, "e": 2.2}]


def test_make_renders_video_preview_and_srt(tmp_path):
    clip = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=3",
                    "-f", "lavfi", "-i", "sine=duration=3", "-shortest", "-pix_fmt", "yuv420p", str(clip)],
                   check=True)
    words = tmp_path / "words.json"
    words.write_text(json.dumps(WORDS))
    out = tmp_path / "out"
    cli.main([str(clip), "-y", "--words", str(words), "--focus", "0.5,0.4", "--zoom", "off",
              "--theme", str(tmp_path / "none.json"), "--out", str(out)])
    assert probe(str(out / "clip-4x5.mp4"))[:2] == (1080, 1350)
    assert (out / "clip-preview.jpg").stat().st_size > 0
    assert "Hello there." in (out / "clip.srt").read_text()
