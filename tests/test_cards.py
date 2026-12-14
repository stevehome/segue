import numpy as np
import pytest
from PIL import Image, ImageDraw

from segue import cards, theme as T
from conftest import EXAMPLE_THEME

W, H = 1080, 1350


@pytest.fixture
def theme():
    return T.load(EXAMPLE_THEME)


def alpha_box(path):
    return Image.open(path).convert("RGBA").getchannel("A").getbbox()


def test_rgb_and_alpha():
    assert cards.rgb("#FF8000")[:3] == (255, 128, 0)
    assert cards.rgb("#000000", 90)[3] == 90


def test_load_logo_none_and_white(theme):
    assert cards.load_logo(None) is None
    px = np.asarray(cards.load_logo(theme["logo"], white=True))
    assert (px[px[..., 3] > 0][:, :3] == 255).all()


def test_wrap_text_respects_the_width(theme):
    f = cards.font(theme, "Bold", 40)
    d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    lines = cards.wrap_text(d, "a fairly long headline that needs more than one line", f, 300)
    assert len(lines) > 1
    assert all(d.textlength(line, font=f) <= 300 for line in lines)


def test_no_logo_means_an_empty_bug(tmp_path):
    cards.logo_bug(T.DEFAULT, W, H, str(tmp_path / "b.png"))
    assert alpha_box(tmp_path / "b.png") is None


@pytest.mark.parametrize("corner, left, top", [
    ("top-left", True, True), ("top-right", False, True),
    ("bottom-left", True, False), ("bottom-right", False, False)])
def test_logo_sits_in_the_chosen_corner(theme, tmp_path, corner, left, top):
    cards.logo_bug(dict(theme, logo_corner=corner), W, H, str(tmp_path / "b.png"))
    x0, y0, x1, y1 = alpha_box(tmp_path / "b.png")
    assert (x1 < W / 2) == left and (y1 < H / 2) == top


def test_title_and_name_overlays_are_full_size_and_not_empty(theme, tmp_path):
    t = cards.title_overlay(theme, W, H, "Three lessons from rolling out AI", str(tmp_path / "t.png"))
    n = cards.name_overlay(theme, W, H, "Ada Lovelace", "Analyst, Engines Ltd", str(tmp_path / "n.png"))
    for p in (t, n):
        assert Image.open(p).size == (W, H) and alpha_box(p)


def test_name_overlay_without_a_role(theme, tmp_path):
    assert alpha_box(cards.name_overlay(theme, W, H, "Ada", None, str(tmp_path / "n.png")))


def test_title_moves_away_from_a_face(theme, tmp_path):
    plain = alpha_box(cards.title_overlay(theme, W, H, "A title", str(tmp_path / "a.png")))
    face = (0, 0, W, int(H * 0.5))
    moved = alpha_box(cards.title_overlay(theme, W, H, "A title", str(tmp_path / "b.png"), avoid=face))
    assert moved != plain


def test_end_card_is_opaque_and_has_content(theme, tmp_path):
    img = Image.open(cards.end_card(theme, W, H, str(tmp_path / "e.png")))
    assert img.size == (W, H) and img.mode == "RGB"
    assert len(np.unique(np.asarray(img.resize((54, 68))).reshape(-1, 3), axis=0)) > 20


def test_end_card_with_only_a_brand_name(tmp_path):
    t = T.merge(T.DEFAULT, {"brand": "Acme"})
    assert Image.open(cards.end_card(t, W, H, str(tmp_path / "e.png"))).size == (W, H)
