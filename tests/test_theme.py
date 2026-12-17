import json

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
    # brand, logo, accent, dark, subtitle style, zoom, headline, link
    answers(monkeypatch, "Acme", "", "#112233", "", "1", "3", "Join us", "acme.com")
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
