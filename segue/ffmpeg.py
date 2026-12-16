"""Which ffmpeg to run: the one named by $SEGUE_FFMPEG, else the one on the PATH."""
import os
import shutil


def exe():
    return os.environ.get("SEGUE_FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"


def found():
    """The full path of the ffmpeg that will run, or None if there isn't one."""
    return shutil.which(exe())
