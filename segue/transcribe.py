"""Speech to timed words.

Every backend returns a list of {"w": word, "s": start, "e": end} in seconds,
measured from the start of the source file.

Backends:
  parakeet  NVIDIA Parakeet TDT 0.6B (English) via sherpa-onnx. Fast on a laptop
            CPU, very accurate, adds punctuation. Model (~640 MB) downloads once
            from the sherpa-onnx GitHub releases into ~/.cache/segue.
  whisper   faster-whisper (any language). `pip install faster-whisper`.
"""
import json
import os
import subprocess
import sys
import tarfile
import urllib.request

import numpy as np

from . import ffmpeg as FF

CACHE = os.path.join(os.path.expanduser("~"), ".cache", "segue")
PARAKEET = "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8"
PARAKEET_URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
                f"{PARAKEET}.tar.bz2")
# SHA-256 of the release file, checked before anything is unpacked.
PARAKEET_SHA256 = "6fc4426b54aa549a0019b8a75b8dea59164e71790a37ac56a045ad57f915f714"
SR = 16000


def load_audio(video, start=0.0, end=None):
    """Mono 16 kHz float32 samples of the video's audio."""
    cmd = [FF.exe(), "-v", "error", "-ss", f"{start:.3f}"]
    if end:
        cmd += ["-to", f"{end:.3f}"]
    cmd += ["-i", video, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _download(url, dest_dir):
    os.makedirs(dest_dir, exist_ok=True)
    tmp = os.path.join(dest_dir, "download.tar.bz2")
    print(f"Downloading speech model (one time, ~640 MB)\n  {url}", file=sys.stderr)

    def hook(n, bs, total):
        if total > 0 and n % 200 == 0:
            print(f"\r  {min(100, n * bs * 100 // total)}%", end="", file=sys.stderr)

    urllib.request.urlretrieve(url, tmp, hook)  # noqa: S310  # nosec B310: fixed https URL, checked below
    if sha256_file(tmp) != PARAKEET_SHA256:
        os.remove(tmp)
        sys.exit("The downloaded speech model didn't match its checksum, so it was deleted. "
                 "Please try again, and open an issue if it keeps happening.")
    print("\r  unpacking...", file=sys.stderr)
    with tarfile.open(tmp) as t:
        t.extractall(dest_dir, filter="data")
    os.remove(tmp)


def _chunks(audio, target=20.0, window=4.0):
    """Split long audio at the quietest moment near every `target` seconds."""
    n, step = len(audio), int(target * SR)
    if n <= step * 1.5:
        return [(0, n)]
    frame = int(0.05 * SR)
    cuts, pos = [0], 0
    while n - pos > step * 1.5:
        a = pos + step - int(window / 2 * SR)
        b = min(n, pos + step + int(window / 2 * SR))
        seg = audio[a:b]
        k = len(seg) // frame
        rms = np.sqrt((seg[:k * frame].reshape(k, frame) ** 2).mean(axis=1))
        pos = a + int(rms.argmin()) * frame + frame // 2
        cuts.append(pos)
    cuts.append(n)
    return list(zip(cuts[:-1], cuts[1:]))


def fetch_speech_model(model_dir=None):
    """Download and unpack the Parakeet model unless it is already cached; returns its folder."""
    model_dir = model_dir or os.path.join(CACHE, PARAKEET)
    if not os.path.exists(os.path.join(model_dir, "tokens.txt")):
        _download(PARAKEET_URL, os.path.dirname(model_dir))
    return model_dir


def parakeet(video, start=0.0, end=None, model_dir=None):
    import sherpa_onnx

    model_dir = fetch_speech_model(model_dir)
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=os.path.join(model_dir, "encoder.int8.onnx"),
        decoder=os.path.join(model_dir, "decoder.int8.onnx"),
        joiner=os.path.join(model_dir, "joiner.int8.onnx"),
        tokens=os.path.join(model_dir, "tokens.txt"),
        model_type="nemo_transducer", num_threads=max(1, (os.cpu_count() or 2) - 1))
    audio = load_audio(video, start, end)
    words = []
    for a, b in _chunks(audio):
        s = rec.create_stream()
        s.accept_waveform(SR, audio[a:b])
        rec.decode_stream(s)
        r = s.result
        off = start + a / SR
        cur = None
        for tok, t in zip(r.tokens, r.timestamps):
            t = off + float(t)
            if tok.startswith((" ", "▁")) or cur is None:
                if cur:
                    words.append(cur)
                cur = {"w": tok.strip(" ▁"), "s": t, "e": t + 0.08}
            else:
                cur["w"] += tok
                cur["e"] = t + 0.08
        if cur:
            words.append(cur)
    words = [w for w in words if w["w"]]
    # A word ends when the next one starts, or at most 0.6 s after its last token.
    for w, nxt in zip(words, words[1:] + [None]):
        w["e"] = min(nxt["s"], w["e"] + 0.5) if nxt else w["e"] + 0.3
        w["s"], w["e"] = round(w["s"], 3), round(max(w["e"], w["s"] + 0.05), 3)
    return words


def whisper(video, start=0.0, end=None, lang=None, size="small"):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit('The whisper backend needs faster-whisper: pip install faster-whisper')
    model = WhisperModel(size, device="auto", compute_type="int8")
    audio = load_audio(video, start, end)
    segs, _ = model.transcribe(audio, language=lang, word_timestamps=True, vad_filter=True)
    return [{"w": w.word.strip(), "s": round(start + w.start, 3), "e": round(start + w.end, 3)}
            for seg in segs for w in seg.words if w.word.strip()]


def transcribe(video, backend="auto", start=0.0, end=None, lang=None):
    if backend == "auto":
        backend = "parakeet" if lang in (None, "en") else "whisper"
    if backend == "parakeet":
        return parakeet(video, start, end)
    return whisper(video, start, end, lang)


def apply_fixes(words, fixes):
    """fixes: {"voter": "rota"}. Matches whole words, keeps punctuation."""
    if not fixes:
        return words
    low = {k.lower(): v for k, v in fixes.items()}
    out = []
    for w in words:
        core = w["w"].strip(".,!?;:\"'")
        rep = low.get(core.lower())
        if rep is not None:
            w = dict(w, w=w["w"].replace(core, rep))
        out.append(w)
    return out


def save(words, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(words, f, indent=1, ensure_ascii=False)
    txt = os.path.splitext(path)[0] + ".txt"
    with open(txt, "w", encoding="utf-8") as f:
        f.write(" ".join(w["w"] for w in words) + "\n")
    return path
