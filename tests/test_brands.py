import os

import pytest

from segue import brands


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A project folder and a separate home, both empty, with the working folder set to the project."""
    proj, h = tmp_path / "proj", tmp_path / "home"
    (h / ".config" / "segue").mkdir(parents=True)
    proj.mkdir()
    monkeypatch.chdir(proj)
    monkeypatch.setenv("HOME", str(h))
    monkeypatch.setenv("USERPROFILE", str(h))
    return proj, h / ".config" / "segue"


def brand(folder, name):
    folder.mkdir(exist_ok=True)
    (folder / f"{name}.json").write_text("{}")


def test_find_returns_the_first_folder_that_has_the_name(home):
    proj, config = home
    brand(proj / "themes", "acme")
    brand(proj / "examples", "acme")
    brand(proj / "examples", "other")
    assert brands.find("acme") == os.path.join("themes", "acme.json")
    assert brands.find("other") == os.path.join("examples", "other.json")


def test_find_looks_in_the_config_folder(home):
    _, config = home
    brand(config, "mine")
    assert brands.find("mine") == str(config / "mine.json")


def test_unknown_brand_says_where_it_looked(home):
    with pytest.raises(SystemExit, match="No brand called nope.*themes, examples.*segue brands"):
        brands.find("nope")


def test_a_near_miss_suggests_the_right_name(home):
    _, config = home
    brand(config, "talk-linkedin")
    brand(config, "general-neon")
    with pytest.raises(SystemExit, match="Did you mean talk-linkedin"):
        brands.find("talk-likedin")


def test_a_far_miss_suggests_nothing(home):
    _, config = home
    brand(config, "general-neon")
    with pytest.raises(SystemExit) as e:
        brands.find("zzz")
    assert "Did you mean" not in str(e.value)


def test_show_lists_every_brand_with_its_place(home, capsys):
    proj, config = home
    brand(proj / "themes", "acme")
    brand(config, "mine")
    brands.show()
    out = capsys.readouterr().out
    assert "acme" in out and os.path.join("themes", "acme.json") in out
    assert "mine" in out and "~" in out and "hidden" not in out


def test_show_marks_a_brand_hidden_by_an_earlier_folder(home, capsys):
    proj, config = home
    brand(proj / "themes", "same")
    brand(config, "same")
    brands.show()
    assert capsys.readouterr().out.count("hidden") == 1


def test_show_with_no_brands_says_what_a_brand_is(home):
    with pytest.raises(SystemExit, match="No brands found.*NAME.json"):
        brands.show()


def test_default_is_the_config_brand_even_if_a_local_theme_exists(home):
    proj, config = home
    brand(config, "default")
    (proj / "segue-theme.json").write_text("{}")
    assert brands.default_path() == str(config / "default.json")


def test_default_falls_back_to_the_local_theme(home):
    proj, _ = home
    (proj / "segue-theme.json").write_text("{}")
    assert brands.default_path() == "segue-theme.json"


def test_default_with_nothing_set_up_is_where_the_first_run_will_save(home):
    _, config = home
    assert brands.default_path() == str(config / "default.json")


def test_show_says_which_brand_a_plain_run_uses(home, capsys):
    _, config = home
    brand(config, "default")
    brand(config, "mine")
    brands.show()
    assert "Used when you name no brand: ~" in capsys.readouterr().out


def test_show_lists_the_local_theme_as_the_default_when_there_are_no_brands(home, capsys):
    proj, _ = home
    (proj / "segue-theme.json").write_text("{}")
    brands.show()
    assert "Used when you name no brand: segue-theme.json" in capsys.readouterr().out
