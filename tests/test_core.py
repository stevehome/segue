import json

import pytest

from segue.captions import build_ass, chunk, readable, to_srt, wrap
from segue.framing import Framer, plan_shots
from segue.theme import DEFAULT, load, merge, norm_hex


def words(text, step=0.3):
    return [{"w": w, "s": i * step, "e": i * step + step * 0.9} for i, w in enumerate(text.split())]


def test_chunks_break_at_sentence_end():
    caps = chunk(words("Hello there everyone. This is a test of the captions."))
    assert caps[0][-1]["w"] == "everyone."


def test_wrap_balances_lines():
    rows = wrap(words("one two three four five six seven eight nine ten"), 20)
    a, b = (len(" ".join(w["w"] for w in r)) for r in rows)
    assert abs(a - b) < 10


def test_ass_contains_every_word():
    ws = words("Subtitles should read on any background.")
    ass = build_ass(ws, 1080, 1350, merge(DEFAULT, {}), 5.0)
    for w in ws:
        assert w["w"].strip(".") in ass


def test_srt_numbering():
    srt = to_srt(words("First sentence here. Second sentence here."))
    assert srt.startswith("1\n00:00:00,000 --> ")
    assert "\n2\n" in srt


def test_shots_cover_clip():
    shots = plan_shots(20.0, [4.0, 8.5, 12.0, 17.0])
    assert shots[0][0] == 0 and shots[-1][1] == 20.0
    assert all(b > a for a, b, _ in shots)
    assert plan_shots(10.0, [5.0], mode="off") == [(0.0, 10.0, 1.0)]


def test_framer_stays_inside_source():
    f = Framer(1920, 1080, 1080, 1350, [(0, 5, 1.3)], [(0.98, 0.02)])
    x, y, w, h = f.window(2.0)
    assert x >= 0 and y >= 0 and x + w <= 1920 + 1e-6 and y + h <= 1080 + 1e-6


def test_colours():
    assert norm_hex("7c5cff") == "#7C5CFF"
    assert readable("#111111") != "#111111"


@pytest.mark.parametrize("bad, text", [
    ({"colors": {"accent": "red"}}, "colors.accent"),
    ({"captions": {"style": "neon"}}, "captions.style"),
    ({"zoom": {"mode": "wobble"}}, "zoom.mode"),
    ({"logo_corner": "middle"}, "logo_corner"),
    ({"captions": {"position": "low"}}, "captions.position"),
    ({"captions": {"max_lines": 3}}, "captions.max_lines"),
    ({"captions": {"max_seconds": 0}}, "captions.max_seconds"),
])
def test_bad_theme_values_exit_with_a_clear_message(tmp_path, bad, text):
    path = tmp_path / "theme.json"
    path.write_text(json.dumps(bad))
    with pytest.raises(SystemExit, match=text):
        load(str(path))
