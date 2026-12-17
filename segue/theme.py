"""Brand theme: load, validate, and ask for what is missing."""
import json
import os
import re
import shutil
import sys

from . import brands

DEFAULT = {
    "brand": "",
    "logo": None,            # PNG/JPG/WebP shown in the corner of the video
    "logo_end": None,        # logo for the end card (defaults to `logo`)
    "logo_white": False,     # recolour the corner logo white so it reads on footage
    "logo_corner": "top-left",
    "colors": {"accent": "#7C5CFF", "dark": "#111318", "text": "#FFFFFF"},
    "font": None,            # path to a .ttf/.otf, or null for the bundled Inter
    "captions": {
        "style": "highlight",  # clean | highlight | box | off
        "position": "auto",    # or a number: caption centre as a fraction of the height
        "size": 1.0,           # multiplier on the default size
        "uppercase": False,
        "max_lines": 2,        # 1 or 2 lines per caption
        "max_seconds": 3.0,    # longest a caption stays up
    },
    "zoom": {"mode": "punch", "strength": 1.2},  # punch | smooth | off
    "end_card": {"headline": "", "cta": "", "seconds": 3.0},
}

HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")


def merge(base, extra):
    out = dict(base)
    for k, v in (extra or {}).items():
        out[k] = merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


CHOICES = {
    ("captions", "style"): ("clean", "highlight", "box", "off"),
    ("zoom", "mode"): ("punch", "smooth", "off"),
}
CORNERS = ("top-left", "top-right", "bottom-left", "bottom-right")


def validate(t, path):
    """Exit with a clear message if a hand-edited theme has a value the renderer can't use."""
    for key in ("accent", "dark", "text"):
        if not HEX.match(t["colors"][key]):
            sys.exit(f"{path}: colors.{key} must be a hex colour like #7C5CFF, not {t['colors'][key]!r}")
    for (group, key), allowed in CHOICES.items():
        if t[group][key] not in allowed:
            sys.exit(f"{path}: {group}.{key} must be one of {', '.join(allowed)}, not {t[group][key]!r}")
    if t["logo_corner"] not in CORNERS:
        sys.exit(f"{path}: logo_corner must be one of {', '.join(CORNERS)}, not {t['logo_corner']!r}")
    if t["captions"]["max_lines"] not in (1, 2):
        sys.exit(f"{path}: captions.max_lines must be 1 or 2, not {t['captions']['max_lines']!r}")
    secs = t["captions"]["max_seconds"]
    if not isinstance(secs, (int, float)) or secs <= 0:
        sys.exit(f"{path}: captions.max_seconds must be a number above 0, not {secs!r}")
    pos = t["captions"]["position"]
    if pos != "auto" and not isinstance(pos, (int, float)):
        sys.exit(f"{path}: captions.position must be \"auto\" or a number like 0.75, not {pos!r}")


def load(path):
    if not path or not os.path.exists(path):
        return merge(DEFAULT, {})
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    t = merge(DEFAULT, raw)
    validate(t, path)
    root = os.path.dirname(os.path.abspath(path))
    for k in ("logo", "logo_end", "font"):
        if t.get(k) and not os.path.isabs(t[k]):
            t[k] = os.path.join(root, t[k])
    return t


def save(theme, path):
    root = os.path.dirname(os.path.abspath(path))
    os.makedirs(root, exist_ok=True)
    out = json.loads(json.dumps(theme))
    for k in ("logo", "logo_end", "font"):
        if out.get(k) and os.path.isabs(out[k]) and out[k].startswith(root + os.sep):
            out[k] = os.path.relpath(out[k], root)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    return path


def norm_hex(s):
    s = s.strip()
    if not HEX.match(s):
        raise ValueError(s)
    return "#" + s.lstrip("#").upper()


# ---------------------------------------------------------------- interview

def ask(q, default=None, check=None, optional=False):
    hint = f" [{default}]" if default not in (None, "") else (" (Enter to skip)" if optional else "")
    while True:
        try:
            a = input(f"  {q}{hint}: ").strip()
        except EOFError:
            a = ""
        if not a:
            if default not in (None, "") or optional:
                return default
            print("    Please enter a value.")
            continue
        if check:
            try:
                return check(a)
            except Exception as e:  # noqa: BLE001
                print(f"    That doesn't look right ({e}). Try again.")
                continue
        return a


def yes(q, default=False):
    try:
        a = input(f"  {q} {'(Y/n)' if default else '(y/N)'}: ").strip()
    except EOFError:
        a = ""
    return default if not a else a.lower().startswith("y")


def _file(p):
    p = os.path.expanduser(p.strip().strip("'\""))
    if not os.path.isfile(p):
        raise ValueError("file not found")
    if p.lower().endswith(".svg"):
        raise ValueError("please export the SVG as a PNG first")
    return os.path.abspath(p)


def choose(q, options, default):
    print(f"  {q}")
    for i, (k, desc) in enumerate(options, 1):
        print(f"    {i}. {k:<10} {desc}")
    keys = [k for k, _ in options]

    def pick(a):
        if a.isdigit() and 1 <= int(a) <= len(keys):
            return keys[int(a) - 1]
        if a in keys:
            return a
        raise ValueError("pick a number from the list")
    return ask("Choose", default, pick)


def _font(p):
    p = _file(p)
    if not p.lower().endswith((".ttf", ".otf")):
        raise ValueError("use a .ttf or .otf font file")
    return p


def _positive(a):
    n = float(a)
    if n <= 0:
        raise ValueError("must be more than 0")
    return n


def _ask_logo(t):
    t["logo"] = ask("Logo file (PNG with a transparent background works best)", t["logo"],
                    _file, optional=True)
    if t["logo"]:
        t["logo_white"] = yes("Is the logo dark? I can make a white copy so it shows up on footage",
                              t["logo_white"])
        t["logo_corner"] = choose("Which corner should the logo sit in?",
                                  [(c, "") for c in CORNERS], t["logo_corner"])


def _ask_colours(t):
    c = t["colors"]
    c["accent"] = ask("Accent colour, as a hex code like #7C5CFF", c["accent"], norm_hex)
    c["dark"] = ask("Dark background colour for the end card", c["dark"], norm_hex)
    c["text"] = ask("Text colour on that dark background", c["text"], norm_hex)


def _ask_look(t):
    t["font"] = ask("Font file, .ttf or .otf (Enter for the bundled Inter)", t["font"], _font, optional=True)
    t["captions"]["style"] = choose("Subtitle style:", [
        ("clean", "white words with a soft shadow"),
        ("highlight", "same, and the spoken word lights up in your accent colour"),
        ("box", "white words on a dark see-through box"),
    ], t["captions"]["style"])
    t["captions"]["size"] = ask("Subtitle size (1.0 is normal, 1.3 is bigger)", t["captions"]["size"], _positive)
    t["zoom"]["mode"] = choose("Auto-zoom:", [
        ("punch", "quick punch-ins between sentences (most energetic)"),
        ("smooth", "slow eased zooms"),
        ("off", "no zooms, just reframing"),
    ], t["zoom"]["mode"])


def _ask_end_card(t):
    e = t["end_card"]
    e["headline"] = ask("End card headline, e.g. 'Join us at the next one'", e["headline"] or None,
                        optional=True)
    e["cta"] = ask("End card link or call to action, e.g. yoursite.com", e["cta"] or None,
                   optional=True)


def copy_assets(t, path):
    """Copy the logo and font into a folder beside the theme, so it works if the originals move."""
    dest = os.path.splitext(os.path.abspath(path))[0]
    for k in ("logo", "logo_end", "font"):
        src = t.get(k)
        if src and os.path.isfile(src) and not os.path.abspath(src).startswith(dest + os.sep):
            os.makedirs(dest, exist_ok=True)
            t[k] = shutil.copy2(src, dest)


def _existing_brand(t, path):
    """The saved brand to edit, if the user agrees; otherwise stop."""
    if not yes(f"A brand called {os.path.basename(path)[:-5]} already exists. Change it?"):
        sys.exit("Nothing changed.")
    saved = load(path)
    saved["brand"] = t["brand"]
    return saved


def interview(theme, path=None):
    """Ask for the brand and save it so the next video needs no questions.

    With no `path` the brand is saved under its own name in the brands folder."""
    if not sys.stdin.isatty():
        return theme
    print("\nLet's set up your brand. Press Enter to keep the answer shown in [brackets].\n")
    t = theme
    t["brand"] = ask("Brand name (also shown on the end card)", t["brand"] or None)
    if path is None:
        path = brands.path_for(t["brand"])
        if os.path.exists(path):
            t = _existing_brand(t, path)
    _ask_logo(t)
    _ask_colours(t)
    _ask_look(t)
    _ask_end_card(t)
    copy_assets(t, path)
    save(t, path)
    print(f"\n  Saved {path}\n")
    return t


def missing(theme):
    return [k for k in ("brand",) if not theme.get(k)]
