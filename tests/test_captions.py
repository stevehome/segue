import pytest

from segue.captions import _ts, build_ass, caption_y, chunk, readable, sentence_ends, to_srt
from segue.theme import DEFAULT, merge


def words(text, step=0.3, at=0.0):
    return [{"w": w, "s": at + i * step, "e": at + i * step + step * 0.9} for i, w in enumerate(text.split())]


def ass(text, style="highlight", **cfg):
    theme = merge(DEFAULT, {"captions": {"style": style, **cfg}})
    return build_ass(words(text), 1080, 1350, theme, 10.0)


@pytest.mark.parametrize("W, H, y", [(1080, 1920, 0.68), (1080, 1350, 0.80), (1080, 1080, 0.82), (1920, 1080, 0.85)])
def test_caption_height_per_format(W, H, y):
    assert caption_y({"position": "auto"}, W, H) == y


def test_caption_height_can_be_set_by_hand():
    assert caption_y({"position": 0.7}, 1080, 1350) == 0.7


def test_timestamps():
    assert _ts(3725.5) == "1:02:05.50"
    assert _ts(-1) == "0:00:00.00"


def test_srt_uses_hours_and_commas():
    assert "01:02:05,500 --> " in to_srt(words("Late one.", at=3725.5))


def test_srt_captions_do_not_overlap():
    srt = to_srt(words("One two three. Four five six. Seven eight nine."))
    times = [line.split(" --> ") for line in srt.splitlines() if " --> " in line]
    assert all(a[1] <= b[0] for a, b in zip(times, times[1:]))


def test_a_long_pause_starts_a_new_caption():
    caps = chunk(words("Hello there") + words("after the pause", at=5.0))
    assert [c[0]["w"] for c in caps] == ["Hello", "after"]


def test_sentence_ends():
    assert sentence_ends(words("One. Two three! Four")) == [pytest.approx(0.27), pytest.approx(0.87)]


def test_readable_keeps_light_colours_and_lightens_dark_ones():
    assert readable("#FFFFFF") == "#FFFFFF"
    assert readable("#000000") != "#000000"


def test_highlight_colours_the_spoken_word():
    assert "\\c&H" in ass("Hello there friend.")


def test_clean_style_has_no_colour_changes():
    assert "\\c&H" not in ass("Hello there friend.", "clean")


def test_box_style_uses_the_box_style():
    out = ass("Hello there friend.", "box")
    assert ",Box,,0,0,0,,{" in out and "Cap,,0,0,0,," not in out


def test_uppercase_option():
    assert "HELLO" in ass("hello there.", "clean", uppercase=True)


def test_braces_in_speech_cannot_break_the_file():
    out = ass("say {bold} now.", "clean")
    assert "(bold)" in out and "{bold}" not in out


def test_size_option_changes_font_size():
    assert ass("hi there.", "clean", size=2.0) != ass("hi there.", "clean")


def test_style_off_writes_no_captions():
    assert "Dialogue" not in ass("Hello there friend.", "off")


def test_max_lines_one_never_breaks_a_caption_onto_two_lines():
    text = "this is a fairly long sentence that would normally wrap onto two lines."
    assert "\\N" in ass(text, "clean") and "\\N" not in ass(text, "clean", max_lines=1)


def test_max_seconds_makes_shorter_captions():
    text = " ".join(["word"] * 20)
    assert len(ass(text, "clean", max_seconds=1.0).splitlines()) > len(ass(text, "clean", max_seconds=3.0).splitlines())
