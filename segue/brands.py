"""Brands are theme files named NAME.json, looked for in a few folders; the first folder wins."""
import difflib
import glob
import os
import re
import sys

CONFIG_DIR = os.path.join("~", ".config", "segue")
BRAND_DIRS = ("themes", "examples", CONFIG_DIR)
LOCAL_THEME = "segue-theme.json"


def slugify(s, fallback="video"):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or fallback


def path_for(name):
    """Where a brand called NAME is saved: ~/.config/segue/<name as a file name>.json."""
    return os.path.join(os.path.expanduser(CONFIG_DIR), slugify(name, "brand") + ".json")


def default_path():
    """The brand used when none is named: ~/.config/segue/default.json, else ./segue-theme.json,
    else the config one (which the first-run questions create)."""
    config = os.path.join(os.path.expanduser(CONFIG_DIR), "default.json")
    if not os.path.exists(config) and os.path.exists(LOCAL_THEME):
        return LOCAL_THEME
    return config


def all_brands():
    """(name, path, hidden) for every brand file; hidden if an earlier folder has the same name."""
    seen, found = set(), []
    for d in BRAND_DIRS:
        for path in sorted(glob.glob(os.path.join(os.path.expanduser(d), "*.json"))):
            name = os.path.basename(path)[:-5]
            found.append((name, path, name in seen))
            seen.add(name)
    return found


def find(name):
    """Path of NAME.json in the first brand folder that has it."""
    for n, path, hidden in all_brands():
        if n == name and not hidden:
            return path
    names = sorted({n for n, _, _ in all_brands()})
    close = difflib.get_close_matches(name, names, n=1)
    hint = f" Did you mean {close[0]}?" if close else ""
    sys.exit(f"No brand called {name}.{hint} Looked for {name}.json in: {', '.join(BRAND_DIRS)}. "
             "List the brands you have with: segue brands")


def _tilde(path):
    home = os.path.expanduser("~")
    return path.replace(home, "~", 1) if path.startswith(home) else path


def show():
    """Print the brands found and where each lives, and which one a plain `segue` run uses."""
    found, default = all_brands(), default_path()
    if not found and not os.path.exists(default):
        sys.exit("No brands found. A brand is a theme file called NAME.json in: " + ", ".join(BRAND_DIRS))
    width = max([len(n) for n, _, _ in found] or [0])
    for name, path, hidden in found:
        print(f"  {name:<{width}}  {_tilde(path)}" + ("   (hidden: an earlier folder has this name)" if hidden else ""))
    if os.path.exists(default):
        print(f"\nUsed when you name no brand: {_tilde(default)}")
