"""Brands are theme files named NAME.json, looked for in a few folders; the first folder wins."""
import difflib
import glob
import os
import sys

BRAND_DIRS = ("themes", "examples", os.path.join("~", ".config", "segue"))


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


def show():
    """Print the brands found and where each lives."""
    found = all_brands()
    if not found:
        sys.exit("No brands found. A brand is a theme file called NAME.json in: " + ", ".join(BRAND_DIRS))
    home = os.path.expanduser("~")
    width = max(len(n) for n, _, _ in found)
    for name, path, hidden in found:
        shown = path.replace(home, "~", 1) if path.startswith(home) else path
        print(f"  {name:<{width}}  {shown}" + ("   (hidden: an earlier folder has this name)" if hidden else ""))
