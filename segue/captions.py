"""Group timed words into captions and write them as an ASS subtitle file.

The look: centred white text with a soft dark halo and a light drop shadow,
so it stays readable on bright skies, white walls and dark stages alike.
"""
import re

SMALL = {"a", "an", "the", "to", "of", "and", "or", "in", "on", "at", "for", "with", "is",
         "it", "i", "my", "our", "your", "we", "but", "so", "that", "this"}


def chunk(words, max_chars=26, max_lines=2, max_dur=3.0):
    """Captions of up to two short lines, broken at punctuation where possible."""
    caps, cur = [], []
    for w in words:
        cand = cur + [w]
        txt = " ".join(x["w"] for x in cand)
        too_long = len(txt) > max_chars * max_lines or cand[-1]["e"] - cand[0]["s"] > max_dur
        gap = cur and w["s"] - cur[-1]["e"] > 0.7
        if cur and (too_long or gap):
            carry = [cur.pop()] if len(cur) > 2 and cur[-1]["w"].lower() in SMALL else []
            caps.append(cur)
            cur = carry + [w]
        else:
            cur = cand
        if re.search(r"[.!?]$", w["w"]) or (re.search(r"[,;:]$", w["w"]) and len(txt) > max_chars * 0.8):
            caps.append(cur)
            cur = []
    if cur:
        caps.append(cur)
    caps = [c for c in caps if c]
    # Don't leave one word on its own: tuck it onto the caption before.
    out = []
    for c in caps:
        if out and len(c) == 1 and not re.search(r"[.!?]$", out[-1][-1]["w"]) \
                and len(" ".join(x["w"] for x in out[-1] + c)) <= max_chars * max_lines + 6:
            out[-1] = out[-1] + c
        else:
            out.append(c)
    return out


def wrap(words, max_chars, max_lines=2):
    """Balanced lines: two lines of similar length beat one long and one short."""
    if max_lines == 1 or len(" ".join(w["w"] for w in words)) <= max_chars or len(words) < 2:
        return [words]
    best = min(range(1, len(words)),
               key=lambda i: max(len(" ".join(w["w"] for w in words[:i])),
                                 len(" ".join(w["w"] for w in words[i:]))))
    return [words[:best], words[best:]]


def sentence_ends(words):
    return [w["e"] for w in words if re.search(r"[.!?]$", w["w"])]


def _col(hex6, alpha=0):
    h = hex6.lstrip("#")
    return f"&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}&"


def _ts(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def _esc(s):
    return s.replace("\\", "").replace("{", "(").replace("}", ")")


def readable(hex6):
    """Lighten a dark accent so a highlighted word still pops on dark footage."""
    h = hex6.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
    if lum >= 0.65:
        return "#" + h
    k = min(0.6, (0.65 - lum) * 1.6)
    return "#%02X%02X%02X" % tuple(round(c + (255 - c) * k) for c in (r, g, b))


def caption_y(cfg, W, H):
    pos = cfg.get("position", "auto")
    if isinstance(pos, (int, float)):
        return pos
    r = H / W
    # Clear of the like/comment buttons on Reels and TikTok, low enough to keep faces clear.
    return 0.68 if r > 1.5 else 0.80 if r > 1.1 else 0.82 if r > 0.9 else 0.85


def build_ass(words, W, H, theme, dur, font_name="Inter"):
    cfg = theme["captions"]
    style = cfg["style"]
    accent = readable(theme["colors"]["accent"])
    text = theme["colors"].get("text", "#FFFFFF")
    size = round(W * (0.07 if H / W > 1.5 else 0.066) * cfg.get("size", 1.0))
    max_chars = max(12, round(1.55 * W / size))
    x, y = W // 2, round(H * caption_y(cfg, W, H))

    head = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Cap,{font_name},{size},{_col(text)},{_col(text)},{_col('#000000', 0x60)},"
        f"{_col('#000000', 0x80)},-1,0,0,0,100,100,0,0,1,2,3,5,60,60,0,1",
        f"Style: Box,{font_name},{size},{_col(text)},{_col(text)},{_col('#000000', 0x50)},"
        f"{_col('#000000', 0x50)},-1,0,0,0,100,100,0,0,3,{round(size * 0.28)},0,5,60,60,0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    ev = []
    caps = [] if style == "off" else chunk(words, max_chars, cfg["max_lines"], cfg["max_seconds"])
    for ci, cap in enumerate(caps):
        start = cap[0]["s"]
        end = min(cap[-1]["e"] + 0.25, dur)
        if ci + 1 < len(caps):
            end = min(end, caps[ci + 1][0]["s"])
        if end - start < 0.12:
            continue
        rows = wrap(cap, max_chars, cfg["max_lines"])
        hl = style == "highlight"
        marks = [(max(w["s"], start), i) for i, w in enumerate(cap)] if hl else [(start, None)]
        marks[0] = (start, marks[0][1])
        for k, (t0, hi) in enumerate(marks):
            t1 = marks[k + 1][0] if k + 1 < len(marks) else end
            if t1 - t0 < 0.01:
                continue
            lines, idx = [], 0
            for row in rows:
                parts = []
                for w in row:
                    word = _esc(w["w"].upper() if cfg.get("uppercase") else w["w"])
                    if hi is not None and idx == hi:
                        word = f"{{\\c{_col(accent)}}}{word}{{\\c{_col(text)}}}"
                    parts.append(word)
                    idx += 1
                lines.append(" ".join(parts))
            body = "\\N".join(lines)
            plain = re.sub(r"\{[^}]*\}", "", body)
            pos = f"\\an5\\pos({x},{y})"
            if style == "box":
                ev.append(f"Dialogue: 1,{_ts(t0)},{_ts(t1)},Box,,0,0,0,,{{{pos}}}{body}")
                continue
            # Layer 0: a wide, very soft dark halo (fill hidden) for contrast on bright footage.
            ev.append(f"Dialogue: 0,{_ts(t0)},{_ts(t1)},Cap,,0,0,0,,"
                      f"{{{pos}\\1a&HFF&\\3c&H000000&\\3a&H78&\\bord{round(size * 0.16)}"
                      f"\\blur{round(size * 0.22)}\\shad0}}{plain}")
            # Layer 1: crisp text with a thin outline and a short soft drop shadow.
            ev.append(f"Dialogue: 1,{_ts(t0)},{_ts(t1)},Cap,,0,0,0,,"
                      f"{{{pos}\\bord{max(1, round(size * 0.025))}\\shad{max(2, round(size * 0.05))}"
                      f"\\blur1}}{body}")
    return "\n".join(head + ev) + "\n"


def to_srt(words, max_chars=32):
    """Plain .srt for platforms that take a caption file (LinkedIn, YouTube)."""
    def t(x):
        ms = round(max(0.0, x) * 1000)
        return f"{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d},{ms % 1000:03d}"
    out = []
    caps = chunk(words, max_chars)
    for i, cap in enumerate(caps, 1):
        end = cap[-1]["e"] + 0.2
        if i < len(caps):
            end = min(end, caps[i][0]["s"])
        lines = "\n".join(" ".join(w["w"] for w in row) for row in wrap(cap, max_chars))
        out.append(f"{i}\n{t(cap[0]['s'])} --> {t(end)}\n{lines}\n")
    return "\n".join(out)
