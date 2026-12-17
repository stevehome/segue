"""Transcript review: flag words a spell-checker doesn't know and ask for corrections."""
import re

from spellchecker import SpellChecker


def core(word):
    return re.sub(r"^\W+|\W+$", "", word).lower()


def unusual(words):
    """Words in the transcript the dictionary doesn't know, in order of first use."""
    cores = [core(w["w"]) for w in words]
    unknown = SpellChecker().unknown([c for c in cores if c])
    return list(dict.fromkeys(c for c in cores if c in unknown))


def ask_fixes(words, ask=None):
    """Ask what each unusual word should be. Enter keeps it. Returns {heard: right}."""
    ask = ask or input
    found = unusual(words)
    if not found:
        return {}
    print("\nThese words look unusual. Type the right spelling, or press Enter to keep it.")
    fixes = {}
    for heard in found:
        right = ask(f"  {heard} -> ").strip()
        if right:
            fixes[heard] = right
    return fixes
