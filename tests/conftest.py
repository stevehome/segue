"""Shared fixtures: tiny synthetic clips made with segue's own ffmpeg (skipped when there is none)."""
import os
import subprocess
from pathlib import Path

import pytest

from segue import ffmpeg as FF

EXAMPLE_THEME = str(Path(__file__).parent.parent / "examples" / "theme.example.json")
WORDS = [{"w": "Hello", "s": 0.2, "e": 0.5}, {"w": "there.", "s": 0.6, "e": 1.0},
         {"w": "Smoke", "s": 1.2, "e": 1.6}, {"w": "test.", "s": 1.7, "e": 2.2}]


def _ffmpeg(path, *args):
    if not FF.found():
        # On CI a missing ffmpeg is a broken setup, not a reason to skip the render tests.
        (pytest.fail if os.environ.get("CI") else pytest.skip)("needs ffmpeg")
    subprocess.run([FF.exe(), "-v", "error", "-y", *args, "-pix_fmt", "yuv420p", str(path)], check=True)
    return str(path)


@pytest.fixture(scope="session")
def clip(tmp_path_factory):
    """3 s, 640x360, 30 fps, with a tone."""
    return _ffmpeg(tmp_path_factory.mktemp("clips") / "clip.mp4",
                   "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=3",
                   "-f", "lavfi", "-i", "sine=duration=3", "-shortest")


@pytest.fixture(scope="session")
def silent_clip(tmp_path_factory):
    """3 s of video with no audio track."""
    return _ffmpeg(tmp_path_factory.mktemp("clips") / "silent.mp4",
                   "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=3")


@pytest.fixture(scope="session")
def cut_clip(tmp_path_factory):
    """2 s red then 2 s blue: one hard cut at 2.0 s."""
    return _ffmpeg(tmp_path_factory.mktemp("clips") / "cut.mp4",
                   "-f", "lavfi", "-i", "color=c=red:s=640x360:d=2:r=30",
                   "-f", "lavfi", "-i", "color=c=blue:s=640x360:d=2:r=30",
                   "-filter_complex", "[0][1]concat=n=2:v=1:a=0")


@pytest.fixture
def words_file(tmp_path):
    import json
    path = tmp_path / "words.json"
    path.write_text(json.dumps(WORDS))
    return str(path)
