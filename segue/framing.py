"""Reframing and auto-zoom.

1. Find the speaker: sample two frames a second and detect faces (OpenCV).
2. Plan shots: a new shot starts at sentence ends, at least ~2 s apart and at
   most ~7 s long. Shots alternate between wide, tight and medium framings.
3. Each shot is centred on the speaker's face for that shot, so a landscape
   clip becomes a well-framed 4:5 or 9:16 video, and the punch-ins land on the face.
"""
import os
import re
import subprocess
import sys

import numpy as np

from . import ffmpeg as FF


def ffmpeg_info(video):
    """What `ffmpeg -i` prints about a file: its streams and duration (then it complains of no output)."""
    return subprocess.run([FF.exe(), "-hide_banner", "-i", video], capture_output=True,
                          encoding="utf-8", errors="replace").stderr


def has_audio(video):
    return bool(re.search(r"Stream #\S+: Audio:", ffmpeg_info(video)))


def probe(video):
    """(width, height, seconds) of the first video stream, as displayed (rotation applied)."""
    info = ffmpeg_info(video)
    size = re.search(r"Video:.*?,\s(\d+)x(\d+)", info)
    length = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", info)
    if not (size and length):
        sys.exit(f"Can't read {video} as a video.")
    w, h = int(size[1]), int(size[2])
    rot = re.search(r"rotation of (-?[\d.]+) degrees", info)
    if rot and abs(round(float(rot[1]))) in (90, 270):
        w, h = h, w
    hh, mm, ss = length.groups()
    return w, h, int(hh) * 3600 + int(mm) * 60 + float(ss)


# Pinned to a commit, so the file can't move or change under us.
YUNET_URL = ("https://github.com/opencv/opencv_zoo/raw/f12e12798e8314f7c074a6656816c048dcc95b7a/"
             "models/face_detection_yunet/face_detection_yunet_2023mar.onnx")
YUNET_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"


def yunet_path():
    return os.path.join(os.path.expanduser("~"), ".cache", "segue", "face_detection_yunet.onnx")


def fetch_face_model():
    """Make sure the YuNet file is cached and matches its checksum; False if it doesn't."""
    import urllib.request

    from .transcribe import sha256_file
    path = yunet_path()
    if not os.path.exists(path) or sha256_file(path) != YUNET_SHA256:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        urllib.request.urlretrieve(YUNET_URL, path)  # noqa: S310  # nosec B310: fixed https URL, checked below
    return sha256_file(path) == YUNET_SHA256


def _note(why):
    print(f"  Note: {why}; using OpenCV's basic face finder, which is less accurate.", file=sys.stderr)


def _detector(w, h):
    """YuNet (accurate, small, MIT) when it can be fetched; OpenCV's Haar cascade otherwise."""
    import cv2
    if hasattr(cv2, "FaceDetectorYN"):
        try:
            if fetch_face_model():
                yn = cv2.FaceDetectorYN.create(yunet_path(), "", (w, h), 0.7)

                def yunet(f):
                    faces = yn.detect(f)[1]
                    return [] if faces is None else [tuple(r[:4]) for r in faces]
                return yunet
            _note("the downloaded face model failed its checksum")
        except Exception as e:  # noqa: BLE001  offline or blocked: fall back
            _note(f"couldn't get the face model ({e})")
    if hasattr(cv2, "CascadeClassifier"):
        casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        mn = max(24, h // 14)

        def haar(f):
            g = cv2.equalizeHist(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
            return [tuple(r) for r in casc.detectMultiScale(g, 1.1, 6, minSize=(mn, mn))]
        return haar
    print("  Note: this OpenCV has no face finder, so faces can't be tracked.", file=sys.stderr)
    return None


def _sharpness(img, r):
    import cv2
    x, y, w, h = (max(0, int(v)) for v in r)
    roi = img[y:y + h, x:x + w]
    if roi.size == 0:
        return 0.0
    return float(cv2.Laplacian(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())


def find_faces(video, start, dur, fps=2.0, width=480):
    """Returns [(t, cx, cy, size)] in source-relative fractions, t from `start`."""
    sw, sh, _ = probe(video)
    h = round(sh * width / sw / 2) * 2
    detect = _detector(width, h)
    if detect is None:
        return []
    raw = subprocess.run([FF.exe(), "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", video,
                          "-vf", f"fps={fps},scale={width}:{h}", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, h, width, 3)
    out = []
    for i, f in enumerate(frames):
        f = np.ascontiguousarray(f)
        found = detect(f)
        if found:
            # Prefer big, sharp faces: skips blurry reflections and posters in the background.
            x, y, fw, fh = max(found, key=lambda r: r[2] * r[3] * _sharpness(f, r))
            out.append((i / fps, (x + fw / 2) / width, (y + fh / 2) / h, fh / h))
    return out


def scene_cuts(video, start, dur, threshold=0.35):
    """Times (from `start`) where the footage itself cuts to a different shot."""
    import re
    log = subprocess.run([FF.exe(), "-hide_banner", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", video,
                          "-vf", f"scale=320:-2,select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"],
                         capture_output=True, encoding="utf-8", errors="replace").stderr
    return [float(t) for t in re.findall(r"pts_time:([\d.]+)", log)]


def plan_shots(dur, sentence_ends, mode="punch", strength=1.2, hold_first=3.0,
               min_len=2.2, max_len=7.0, hard_cuts=()):
    """[(t0, t1, zoom)] covering 0..dur. `hard_cuts` (cuts already in the footage) always start a shot."""
    hard = sorted(t for t in hard_cuts if 0.3 < t < dur - 0.3)
    if mode == "off":
        b = [0.0] + hard + [dur]
        return [(a, c, 1.0) for a, c in zip(b, b[1:])]
    cuts, last = [], 0.0
    for t in sorted(sentence_ends) + [dur]:
        while hard and hard[0] <= t:
            cuts.append(hard[0])
            last = hard.pop(0)
        while t - last > max_len + 0.01:
            last += max_len * 0.62
            cuts.append(last)
        if t - last >= min_len and dur - t >= min_len * 0.6 and t >= hold_first:
            cuts.append(t)
            last = t
    cuts += hard
    bounds = [0.0] + sorted(c for c in cuts if 0 < c < dur) + [dur]
    s = strength
    cycle = [1.0, s, 1.0 + (s - 1) * 0.45, s * 1.04]
    return [(a, b, cycle[i % len(cycle)]) for i, (a, b) in enumerate(zip(bounds, bounds[1:]))]


def shot_centres(shots, faces, focus=None):
    """Median face position per shot; falls back to the whole clip, then to `focus`."""
    default = focus or (0.5, 0.38)
    if faces:
        arr = np.array([(cx, cy) for _, cx, cy, _ in faces])
        default = tuple(np.median(arr, axis=0)) if not focus else focus
    out = []
    for a, b, _ in shots:
        inside = [(cx, cy) for t, cx, cy, _ in faces if a - 0.25 <= t <= b + 0.25]
        out.append(tuple(np.median(np.array(inside), axis=0)) if len(inside) >= 2 and not focus else default)
    return out


class Framer:
    """Gives the crop window (x, y, w, h) in source pixels for any time t."""

    def __init__(self, sw, sh, W, H, shots, centres, mode="punch", ease=0.45, drift=0.03):
        self.sw, self.sh, self.mode, self.ease, self.drift = sw, sh, mode, ease, drift
        a = W / H
        self.bw, self.bh = (sh * a, sh) if sw / sh > a else (sw, sw / a)
        self.shots, self.centres = shots, centres

    def _state(self, i, t):
        a, b, z = self.shots[i]
        p = (t - a) / max(0.01, b - a)
        cx, cy = self.centres[i]
        return z * (1 + self.drift * min(1, max(0, p))), cx, cy

    def window(self, t):
        i = next((k for k, (a, b, _) in enumerate(self.shots) if t < b), len(self.shots) - 1)
        z, cx, cy = self._state(i, t)
        if self.mode == "smooth" and i > 0 and t - self.shots[i][0] < self.ease:
            k = (t - self.shots[i][0]) / self.ease
            k = k * k * (3 - 2 * k)
            z0, x0, y0 = self._state(i - 1, self.shots[i][0])
            z, cx, cy = z0 + (z - z0) * k, x0 + (cx - x0) * k, y0 + (cy - y0) * k
        w, h = self.bw / z, self.bh / z
        x = cx * self.sw - w / 2
        y = cy * self.sh - h * 0.40   # face sits a little above the middle
        x = min(max(0, x), self.sw - w)
        y = min(max(0, y), self.sh - h)
        return x, y, w, h
