"""Brand theme: load, validate, and ask for what is missing."""
import json
import os
import re
import sys

DEFAULT = {
    "brand": "",
    "logo": None,            # PNG/JPG/WebP shown in the corner of the video
    "logo_end": None,        # logo for the end card (defaults to `logo`)
    "logo_white": False,     # recolour the corner logo white so it reads on footage
    "logo_corner": "top-left",
    "colors": {"accent": "#7C5CFF", "dark": "#111318", "text": "#FFFFFF"},
    "font": None,            # path to a .ttf/.otf, or null for the bundled Inter
    "captions": {
        "style": "highlight",  # clean | highlight | box
        "position": "auto",    # or a number: caption centre as a fraction of the height
        "size": 1.0,           # multiplier on the default size
        "uppercase": False,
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
    ("captions", "style"): ("clean", "highlight", "box"),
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


def interview(theme, path):
    """Ask for the brand basics and save them so the next video needs no questions."""
    if not sys.stdin.isatty():
        return theme
    print("\nLet's set up your brand. This is saved to", path, "so you only do it once.\n")
    t = theme
    t["brand"] = ask("Brand or event name", t["brand"] or None)
    t["logo"] = ask("Logo file (PNG with a transparent background works best)", t["logo"],
                    _file, optional=True)
    if t["logo"]:
        t["logo_white"] = yes("Is the logo dark? I can make a white copy so it shows up on footage",
                              t["logo_white"])
    c = t["colors"]
    c["accent"] = ask("Accent colour, as a hex code like #7C5CFF", c["accent"], norm_hex)
    c["dark"] = ask("Dark background colour for the end card", c["dark"], norm_hex)
    t["captions"]["style"] = choose("Subtitle style:", [
        ("clean", "white words with a soft shadow"),
        ("highlight", "same, and the spoken word lights up in your accent colour"),
        ("box", "white words on a dark see-through box"),
    ], t["captions"]["style"])
    t["zoom"]["mode"] = choose("Auto-zoom:", [
        ("punch", "quick punch-ins between sentences (most energetic)"),
        ("smooth", "slow eased zooms"),
        ("off", "no zooms, just reframing"),
    ], t["zoom"]["mode"])
    e = t["end_card"]
    e["headline"] = ask("End card headline, e.g. 'Join us at the next one'", e["headline"] or None,
                        optional=True)
    e["cta"] = ask("End card link or call to action, e.g. yoursite.com", e["cta"] or None,
                   optional=True)
    save(t, path)
    print(f"\n  Saved {path}\n")
    return t


def missing(theme):
    return [k for k in ("brand",) if not theme.get(k)]
