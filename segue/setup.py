"""`segue setup`: download the models up front, so the first video doesn't stall."""
import sys

from . import doctor, framing, theme, transcribe

MODELS = [("face model", "about 0.2 MB", doctor.check_face_model, framing.fetch_face_model),
          ("speech model", "about 640 MB", doctor.check_speech_model, transcribe.fetch_speech_model)]


def missing():
    """The models not downloaded yet, as (label, size, check, fetch)."""
    return [m for m in MODELS if not m[2]()[0]]


def run(yes=False):
    """Download whatever is missing, after asking unless `yes` or not in a terminal."""
    todo = missing()
    if not todo:
        return print("Everything is downloaded already.")
    print("segue will download:")
    for label, size, *_ in todo:
        print(f"  {label} ({size})")
    if sys.stdin.isatty() and not yes and not theme.yes("Download now?", default=True):
        sys.exit("Nothing downloaded. Run segue setup when you're ready.")
    for label, _, _, fetch in todo:
        try:
            ok = fetch()
        except OSError as e:
            sys.exit(f"Couldn't download the {label}: {e}")
        if not ok:
            sys.exit(f"The {label} failed its checksum, so it wasn't kept. Please try again.")
    print("Done.")
