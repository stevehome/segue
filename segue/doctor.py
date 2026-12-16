"""`segue doctor`: check that everything segue needs is in place, and say how to fix what isn't."""
import os
import re
import shutil
import subprocess
import sys

from . import framing, transcribe

FFMPEG_HELP = ("Mac: brew install ffmpeg-full, then: export PATH=\"$(brew --prefix ffmpeg-full)/bin:$PATH\"\n"
               "Windows: winget install Gyan.FFmpeg\n"
               "Linux: sudo apt install ffmpeg")


def ffmpeg_has_ass():
    """True if this ffmpeg was built with libass, which draws the subtitles."""
    filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True,
                             encoding="utf-8", errors="replace").stdout
    return bool(re.search(r"^\s*\S+\s+ass\s+\S+->\S+", filters, re.M))


def check_python():
    ok = sys.version_info >= (3, 10)
    return ok, f"Python {sys.version.split()[0]}", "install Python 3.10 or newer"


def check_ffmpeg():
    found = shutil.which("ffmpeg") and shutil.which("ffprobe")
    return bool(found), shutil.which("ffmpeg") or "not found", FFMPEG_HELP


def check_subtitles():
    if not shutil.which("ffmpeg"):
        return False, "needs ffmpeg first", FFMPEG_HELP
    ok = ffmpeg_has_ass()
    return ok, "ffmpeg can draw subtitles" if ok else "this ffmpeg has no libass", FFMPEG_HELP


def check_opencv():
    import cv2
    ok = hasattr(cv2, "FaceDetectorYN") or hasattr(cv2, "CascadeClassifier")
    return ok, f"OpenCV {cv2.__version__}", "reinstall segue: it needs opencv-python-headless 4.x"


def check_face_model():
    path = framing.yunet_path()
    ok = os.path.exists(path) and transcribe.sha256_file(path) == framing.YUNET_SHA256
    return ok, "downloaded" if ok else "not downloaded yet (small, fetched on first use)", ""


def check_speech_model():
    ok = os.path.exists(os.path.join(transcribe.CACHE, transcribe.PARAKEET, "tokens.txt"))
    return ok, "downloaded" if ok else "not downloaded yet (about 640 MB, fetched on first use)", ""


REQUIRED = [("Python", check_python), ("ffmpeg and ffprobe", check_ffmpeg),
            ("Subtitles (libass)", check_subtitles), ("OpenCV", check_opencv)]
MODELS = [("Face model", check_face_model), ("Speech model", check_speech_model)]


def run():
    """Print one line per check; exit 1 if something required is missing."""
    failed = False
    for label, check in REQUIRED + MODELS:
        ok, detail, fix = check()
        required = (label, check) in REQUIRED
        mark = "ok" if ok else ("FAIL" if required else "todo")
        print(f"  [{mark:>4}] {label}: {detail}")
        if not ok and fix:
            print("         fix: " + fix.replace("\n", "\n              "))
        failed = failed or (required and not ok)
    sys.exit(1 if failed else 0)
