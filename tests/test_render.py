import pytest
from PIL import Image

from segue import render as R, theme as T
from segue.framing import Framer, probe
from conftest import EXAMPLE_THEME, WORDS


def test_audio_detection(clip, silent_clip):
    assert R.has_audio(clip) and not R.has_audio(silent_clip)


def test_filter_paths_are_escaped():
    assert R._fpath("C:\\a b\\it's.ass") == "C\\:/a b/it\\'s.ass"


def test_face_box_needs_a_nearby_face():
    framer = Framer(640, 360, 1080, 1350, [(0, 5, 1.0)], [(0.5, 0.4)])
    assert R._face_box([], framer, 640, 360, 1080, 1.0) is None
    assert R._face_box([(30.0, 0.5, 0.4, 0.3)], framer, 640, 360, 1080, 1.0) is None
    x0, y0, x1, y1 = R._face_box([(1.0, 0.5, 0.4, 0.3)], framer, 640, 360, 1080, 1.0)
    assert x0 < x1 and y0 < y1


def test_contact_sheet_is_a_strip_of_stills(clip, tmp_path):
    sheet = Image.open(R.contact_sheet(clip, str(tmp_path / "s.jpg"), width=100))
    assert sheet.width > 5 * 100 and sheet.height > 50


@pytest.mark.parametrize("fmt", ["1x1", "16x9", "9x16"])
def test_every_format_renders_at_its_size(clip, tmp_path, fmt):
    out = R.render(clip, str(tmp_path / "o.mp4"), T.merge(T.DEFAULT, {"zoom": {"mode": "off"}}),
                   WORDS, fmt, focus=(0.5, 0.4), quiet=True)
    assert probe(out)[:2] == R.FORMATS[fmt]


def test_full_treatment_on_a_silent_clip(silent_clip, tmp_path):
    """Title, name tag, tracked faces, smooth zoom, end card, and no source audio."""
    theme = T.load(EXAMPLE_THEME)
    theme["zoom"]["mode"] = "smooth"
    faces = [(t / 2, 0.5, 0.4, 0.3) for t in range(6)]
    out = R.render(silent_clip, str(tmp_path / "o.mp4"), theme, WORDS, "4x5", title="A title",
                   name="Ada", role="Analyst", faces=faces, quiet=True)
    assert R.has_audio(out)
    assert probe(out)[2] > 5.0   # 3 s of talk plus the end card, less the dissolve


def test_start_and_end_trim_the_clip(clip, tmp_path):
    out = R.render(clip, str(tmp_path / "o.mp4"), T.merge(T.DEFAULT, {"zoom": {"mode": "off"}}),
                   WORDS, start=1.0, end=2.0, focus=(0.5, 0.4), quiet=True)
    assert probe(out)[2] == pytest.approx(1.0, abs=0.15)
