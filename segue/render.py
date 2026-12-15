"""Put it all together: reframe + zoom, logo, title, name tag, subtitles, end card."""
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

from . import cards
from .captions import build_ass, sentence_ends
from .framing import Framer, plan_shots, probe, scene_cuts, shot_centres

FORMATS = {"4x5": (1080, 1350), "9x16": (1080, 1920), "1x1": (1080, 1080), "16x9": (1920, 1080)}
FPS = 30
DISSOLVE = 0.7


def has_audio(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                          "stream=index", "-of", "csv=p=0", video], capture_output=True, encoding="utf-8", errors="replace").stdout
    return bool(out.strip())


def _fpath(p):
    """Escape a path for use inside an ffmpeg filter graph."""
    return p.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _face_box(faces, framer, dw, dh, W, t):
    """Where the speaker's face sits in the output frame at time t, in output pixels."""
    near = [f for f in faces if abs(f[0] - t) <= 2.0]
    if not near:
        return None
    _, cx, cy, size = (float(v) for v in np.median(np.array(near), axis=0))
    x, y, w, h = framer.window(t)
    s = W / w
    fh = size * dh * 1.15
    fx, fy = cx * dw, cy * dh
    return ((fx - fh * 0.45 - x) * s, (fy - fh * 0.6 - y) * s, (fx + fh * 0.45 - x) * s, (fy + fh * 0.5 - y) * s)


def render(*args, **kwargs):
    """Render one video; scratch files live in a temp folder that is always removed."""
    tmp = tempfile.mkdtemp(prefix="segue-")
    try:
        return _render(*args, tmp=tmp, **kwargs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _render(video, out_file, theme, words, fmt="4x5", start=0.0, end=None, title=None, name=None,
            role=None, faces=(), focus=None, quiet=False, verbose=False, *, tmp):
    W, H = FORMATS[fmt]
    sw, sh, length = probe(video)
    end = min(end or length, length)
    dur = round((end - start) * FPS) / FPS
    rel = [dict(w, s=w["s"] - start, e=w["e"] - start) for w in words
           if w["e"] > start and w["s"] < end]
    z = theme["zoom"]
    hold = 3.4 if title else 1.2
    cuts = scene_cuts(video, start, dur)
    shots = plan_shots(dur, sentence_ends(rel), z.get("mode", "punch"), z.get("strength", 1.2), hold,
                       hard_cuts=cuts)
    centres = shot_centres(shots, list(faces), focus)

    # Decode only as large as the tightest crop needs.
    probe_framer = Framer(sw, sh, W, H, shots, centres)
    zmax = max(s[2] for s in shots) * 1.04
    k = min(1.0, W * zmax * 1.05 / probe_framer.bw)
    dw, dh = round(sw * k / 2) * 2, round(sh * k / 2) * 2
    framer = Framer(dw, dh, W, H, shots, centres, z.get("mode", "punch"),
                    drift=0.0 if z.get("mode") == "off" else 0.03)

    ass = os.path.join(tmp, "captions.ass")
    font_name, fonts_dir = "Inter", cards.FONTS
    if theme.get("font") and os.path.exists(theme["font"]):
        from PIL import ImageFont
        font_name = ImageFont.truetype(theme["font"], 20).getname()[0]
        fonts_dir = os.path.dirname(os.path.abspath(theme["font"]))
    with open(ass, "w", encoding="utf-8") as f:
        f.write(build_ass(rel, W, H, theme, dur, font_name))
    bug = cards.logo_bug(theme, W, H, os.path.join(tmp, "bug.png"))
    ec = float(theme.get("end_card", {}).get("seconds", 3.0) or 0)
    has_card = ec > 0 and (theme.get("logo") or theme.get("brand") or theme["end_card"].get("cta"))

    inputs = ["-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    audio = has_audio(video)
    inputs += (["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", video] if audio else
               ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"])
    inputs += ["-loop", "1", "-t", f"{dur:.3f}", "-i", bug]
    fc = ["[0:v]setsar=1[v0]", "[2:v]format=rgba[bug]", "[v0][bug]overlay=0:0[v1]"]
    last, n = "v1", 3

    def timed(png, a, b):
        nonlocal last, n
        inputs.extend(["-loop", "1", "-t", f"{dur:.3f}", "-i", png])
        fc.append(f"[{n}:v]format=rgba,fade=t=in:st={a:.2f}:d=0.3:alpha=1,"
                  f"fade=t=out:st={b - 0.3:.2f}:d=0.3:alpha=1[g{n}]")
        fc.append(f"[{last}][g{n}]overlay=0:0:enable='between(t,{a:.2f},{b:.2f})'[v{n}]")
        last, n = f"v{n}", n + 1

    if title:
        timed(cards.title_overlay(theme, W, H, title, os.path.join(tmp, "title.png"),
                                  avoid=_face_box(faces, framer, dw, dh, W, 1.2)), 0.15, min(3.3, dur))
    if name:
        a = 3.5 if title else 0.4
        b = min(a + 4.2, dur - 0.2)
        # The name belongs to the first speaker: take it off before the footage cuts away.
        b = min([b] + [c - 0.1 for c in cuts if c > a + 1.5])
        if b > a + 1.5:
            timed(cards.name_overlay(theme, W, H, name, role, os.path.join(tmp, "name.png")), a, b)
    fc.append(f"[{last}]ass=filename='{_fpath(ass)}':fontsdir='{_fpath(fonts_dir)}',"
              f"format=yuv420p,settb=AVTB[talk]")
    fc.append("[1:a]aresample=48000,aformat=channel_layouts=stereo[a0]")
    if has_card:
        card = cards.end_card(theme, W, H, os.path.join(tmp, "end.png"))
        x = min(DISSOLVE, dur / 4)
        inputs += ["-loop", "1", "-t", f"{ec:.3f}", "-i", card,
                   "-f", "lavfi", "-t", f"{ec:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        # Keep the speaker's natural audio right to the end; only fade it under the dissolve.
        fc += [f"[{n}:v]fps={FPS},format=yuv420p,setsar=1,settb=AVTB[card]",
               f"[talk][card]xfade=transition=fade:duration={x:.2f}:offset={dur - x:.3f}[v]",
               f"[a0]afade=t=out:st={dur - x:.3f}:d={x:.2f}[ta]",
               f"[{n + 1}:a]atrim=0:{ec - x:.3f}[sil]",
               "[ta][sil]concat=n=2:v=0:a=1,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]"]
    else:
        fc += ["[talk]null[v]", "[a0]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]"]
    os.makedirs(os.path.dirname(os.path.abspath(out_file)), exist_ok=True)
    log = open(os.path.join(tmp, "ffmpeg.log"), "w+", encoding="utf-8", errors="replace")
    level = "info" if verbose else "error"
    enc = subprocess.Popen(
        ["ffmpeg", "-v", level, "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-profile:v", "high",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out_file], stdin=subprocess.PIPE, stderr=log)
    dec = subprocess.Popen(
        ["ffmpeg", "-v", level, "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", video,
         "-vf", f"fps={FPS},scale={dw}:{dh}:flags=bicubic", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE, stderr=log)

    import cv2
    total, size, frame = round(dur * FPS), dw * dh * 3, None
    try:
        for i in range(total):
            buf = dec.stdout.read(size)
            if len(buf) == size:
                frame = np.frombuffer(buf, np.uint8).reshape(dh, dw, 3)
            x, y, w, h = framer.window(i / FPS)
            s = W / w
            m = np.float32([[s, 0, -x * s], [0, s, -y * s]])
            out = cv2.warpAffine(frame, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            enc.stdin.write(out.tobytes())
            if not quiet and i % FPS == 0:
                print(f"\r  {fmt}: {100 * i // total}%", end="", file=sys.stderr, flush=True)
        enc.stdin.close()
    except BrokenPipeError:
        pass  # the encoder exited early; ffmpeg has printed why
    finally:
        dec.kill()
        dec.communicate()
    failed = enc.wait() != 0
    log.seek(0)
    text = log.read().strip()
    log.close()
    if failed:
        # The first lines hold the cause; later ones are the decoder complaining about the dead pipe.
        sys.exit("ffmpeg failed while encoding:\n" + "\n".join(text.splitlines()[:8]))
    if verbose and text:
        print(text, file=sys.stderr)
    if not quiet:
        print(f"\r  {fmt}: done   ", file=sys.stderr)
    return out_file


def contact_sheet(video, path, times=None, width=360):
    """A strip of stills from the finished video, for a quick look."""
    from PIL import Image
    _, _, length = probe(video)
    times = times or [length * f for f in (0.08, 0.3, 0.55, 0.78)] + [length - 0.8]
    ims = []
    for t in times:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1",
                              "-vf", f"scale={width}:-2", "-f", "image2pipe", "-vcodec", "png", "-"],
                             capture_output=True).stdout
        import io
        if raw:
            ims.append(Image.open(io.BytesIO(raw)).convert("RGB"))
    gap = 12
    sheet = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) + 1), ims[0].height + 2 * gap),
                      (24, 24, 24))
    x = gap
    for im in ims:
        sheet.paste(im, (x, gap))
        x += im.width + gap
    sheet.save(path, quality=88)
    return path
