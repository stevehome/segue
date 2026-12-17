import json
import os

import pytest

from segue import theme as T
from conftest import EXAMPLE_THEME


def answers(monkeypatch, *typed):
    it = iter(typed)
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(it))


def test_merge_is_nested_and_leaves_the_base_alone():
    out = T.merge(T.DEFAULT, {"colors": {"accent": "#000000"}, "brand": "X"})
    assert out["colors"]["accent"] == "#000000" and out["colors"]["dark"] == T.DEFAULT["colors"]["dark"]
    assert T.DEFAULT["colors"]["accent"] == "#7C5CFF"


def test_load_without_a_file_gives_defaults(tmp_path):
    assert T.load(str(tmp_path / "none.json")) == T.DEFAULT
    assert T.load(None) == T.DEFAULT


def test_load_resolves_relative_paths_and_save_makes_them_relative_again(tmp_path):
    (tmp_path / "theme.json").write_text(json.dumps({"logo": "l.png", "font": "f.ttf"}))
    t = T.load(str(tmp_path / "theme.json"))
    assert t["logo"] == str(tmp_path / "l.png")
    T.save(t, str(tmp_path / "out.json"))
    assert json.load(open(tmp_path / "out.json"))["logo"] == "l.png"


def test_example_theme_is_valid():
    assert T.load(EXAMPLE_THEME)["brand"]


def test_norm_hex_rejects_junk():
    with pytest.raises(ValueError):
        T.norm_hex("blue")


def test_missing_lists_unset_brand():
    assert T.missing(T.DEFAULT) == ["brand"]
    assert T.missing(T.merge(T.DEFAULT, {"brand": "X"})) == []


def test_ask_uses_default_on_enter(monkeypatch):
    answers(monkeypatch, "")
    assert T.ask("q", default="d") == "d"


def test_ask_repeats_until_a_value_is_given(monkeypatch):
    answers(monkeypatch, "", "x")
    assert T.ask("q") == "x"


def test_ask_repeats_until_the_check_passes(monkeypatch):
    answers(monkeypatch, "bad", "#abcdef")
    assert T.ask("q", check=T.norm_hex) == "#ABCDEF"


def test_optional_ask_can_be_skipped(monkeypatch):
    answers(monkeypatch, "")
    assert T.ask("q", optional=True) is None


def test_yes(monkeypatch):
    answers(monkeypatch, "y", "", "n")
    assert T.yes("q") is True
    assert T.yes("q", default=True) is True
    assert T.yes("q", default=True) is False


def test_choose_by_number_or_name(monkeypatch):
    opts = [("a", ""), ("b", "")]
    answers(monkeypatch, "2", "a")
    assert T.choose("q", opts, "a") == "b"
    assert T.choose("q", opts, "b") == "a"


def test_file_check(tmp_path):
    f = tmp_path / "logo.png"
    f.write_bytes(b"x")
    assert T._file(f"'{f}'") == str(f)
    with pytest.raises(ValueError, match="not found"):
        T._file(str(tmp_path / "no.png"))
    svg = tmp_path / "l.svg"
    svg.write_bytes(b"x")
    with pytest.raises(ValueError, match="PNG"):
        T._file(str(svg))


def test_interview_skips_when_not_a_terminal(tmp_path):
    assert T.interview(T.merge(T.DEFAULT, {}), str(tmp_path / "t.json")) == T.DEFAULT
    assert not (tmp_path / "t.json").exists()


def test_interview_saves_the_answers(monkeypatch, tmp_path):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    # brand, logo, accent, dark, text, font, subtitle style, size, zoom, headline, link
    answers(monkeypatch, "Acme", "", "#112233", "", "", "", "1", "", "3", "Join us", "acme.com")
    path = str(tmp_path / "theme.json")
    T.interview(T.merge(T.DEFAULT, {}), path)
    saved = T.load(path)
    assert saved["brand"] == "Acme" and saved["colors"]["accent"] == "#112233"
    assert saved["captions"]["style"] == "clean" and saved["zoom"]["mode"] == "off"
    assert saved["end_card"] == {"headline": "Join us", "cta": "acme.com", "seconds": 3.0}


def test_save_creates_the_folder(tmp_path):
    path = tmp_path / "not" / "there" / "yet" / "default.json"
    T.save(T.merge(T.DEFAULT, {"brand": "Acme"}), str(path))
    assert T.load(str(path))["brand"] == "Acme"


SKIP = ""


def terminal(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)


def test_the_logo_and_font_are_copied_beside_the_theme(monkeypatch, tmp_path):
    terminal(monkeypatch)
    logo, font = tmp_path / "my logo.png", tmp_path / "Brand.ttf"
    logo.write_bytes(b"png")
    font.write_bytes(b"ttf")
    # brand, logo, dark logo?, corner, accent, dark, text, font, style, size, zoom, headline, link
    answers(monkeypatch, "Acme", str(logo), "n", "2", SKIP, SKIP, "#ABCDEF", str(font), SKIP, "1.3", SKIP, SKIP, SKIP)
    path = tmp_path / "brands" / "acme.json"
    T.interview(T.merge(T.DEFAULT, {}), str(path))
    raw = json.loads(path.read_text())
    assert raw["logo"] == os.path.join("acme", "my logo.png") and raw["font"] == os.path.join("acme", "Brand.ttf")
    assert (tmp_path / "brands" / "acme" / "my logo.png").read_bytes() == b"png"
    assert raw["logo_corner"] == "top-right" and raw["colors"]["text"] == "#ABCDEF"
    assert raw["captions"]["size"] == 1.3
    assert logo.exists()
    assert T.load(str(path))["logo"] == str(tmp_path / "brands" / "acme" / "my logo.png")


def test_a_font_must_be_ttf_or_otf(monkeypatch, tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text("x")
    answers(monkeypatch, str(notes), SKIP)
    assert T.ask("Font", None, T._font, optional=True) is None


def test_subtitle_size_must_be_more_than_zero(monkeypatch):
    answers(monkeypatch, "0", "-1", "abc", "1.3")
    assert T.ask("Size", 1.0, T._positive) == 1.3


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    terminal(monkeypatch)
    return tmp_path / ".config" / "segue"


def test_without_a_path_the_brand_is_saved_under_its_own_name(monkeypatch, home):
    answers(monkeypatch, "Acme Co", *[SKIP] * 10)
    T.interview(T.merge(T.DEFAULT, {}))
    assert T.load(str(home / "acme-co.json"))["brand"] == "Acme Co"


def test_an_existing_brand_can_be_changed_and_keeps_its_other_answers(monkeypatch, home):
    T.save(T.merge(T.DEFAULT, {"brand": "Acme", "colors": {"accent": "#123456"}}), str(home / "acme.json"))
    answers(monkeypatch, "ACME", "y", *[SKIP] * 8, "New headline", SKIP)
    T.interview(T.merge(T.DEFAULT, {}))
    saved = T.load(str(home / "acme.json"))
    assert saved["brand"] == "ACME" and saved["colors"]["accent"] == "#123456"
    assert saved["end_card"]["headline"] == "New headline"


def test_an_existing_brand_is_left_alone_if_you_decline(monkeypatch, home):
    T.save(T.merge(T.DEFAULT, {"brand": "Acme"}), str(home / "acme.json"))
    answers(monkeypatch, "Acme", "n")
    with pytest.raises(SystemExit, match="Nothing changed"):
        T.interview(T.merge(T.DEFAULT, {}))
