"""Which ffmpeg to run: $SEGUE_FFMPEG if set, else the one bundled with segue, else the one on the PATH."""
import os
import shutil


def bundled():
    """The ffmpeg shipped inside the imageio-ffmpeg package, or None if it isn't there."""
    import imageio_ffmpeg
    path = imageio_ffmpeg.get_ffmpeg_exe()
    return path if os.path.isfile(path) else None


def exe():
    return os.environ.get("SEGUE_FFMPEG") or bundled() or shutil.which("ffmpeg") or "ffmpeg"


def found():
    """The full path of the ffmpeg that will run, or None if there isn't one."""
    return shutil.which(exe())
