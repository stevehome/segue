import json
import sys
import tarfile
from types import SimpleNamespace

import numpy as np
import pytest

from segue import transcribe as TR


def w(text):
    return {"w": text, "s": 0.0, "e": 0.1}


def test_fixes_match_whole_words_and_keep_punctuation():
    out = TR.apply_fixes([w("Voter,"), w("voters"), w("voter")], {"voter": "rota"})
    assert [x["w"] for x in out] == ["rota,", "voters", "rota"]


def test_no_fixes_returns_words_untouched():
    words = [w("a")]
    assert TR.apply_fixes(words, {}) is words


def test_fixes_do_not_change_the_input():
    words = [w("voter")]
    TR.apply_fixes(words, {"voter": "rota"})
    assert words[0]["w"] == "voter"


def test_short_audio_is_one_chunk():
    assert TR._chunks(np.zeros(TR.SR * 10, np.float32)) == [(0, TR.SR * 10)]


def test_long_audio_splits_in_the_quiet_gap_and_covers_everything():
    audio = np.random.default_rng(0).normal(0, 0.1, TR.SR * 45).astype(np.float32)
    audio[19 * TR.SR:21 * TR.SR] = 0
    chunks = TR._chunks(audio)
    assert len(chunks) == 2
    assert chunks[0][0] == 0 and chunks[-1][1] == len(audio)
    assert chunks[0][1] == chunks[1][0]
    assert 19 * TR.SR <= chunks[0][1] <= 21 * TR.SR


def test_save_writes_json_and_plain_text(tmp_path):
    path = str(tmp_path / "talk.words.json")
    TR.save([w("Hello"), w("world.")], path)
    assert json.load(open(path))[0]["w"] == "Hello"
    assert (tmp_path / "talk.words.txt").read_text() == "Hello world.\n"


def test_sha256_file(tmp_path):
    f = tmp_path / "x"
    f.write_bytes(b"abc")
    assert TR.sha256_file(str(f)) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_load_audio_is_mono_16k_float32(clip):
    audio = TR.load_audio(clip)
    assert audio.dtype == np.float32
    assert abs(len(audio) - 3 * TR.SR) < 0.1 * TR.SR


def test_backend_choice(monkeypatch):
    monkeypatch.setattr(TR, "parakeet", lambda *a: "parakeet")
    monkeypatch.setattr(TR, "whisper", lambda *a: "whisper")
    assert TR.transcribe("v") == "parakeet"
    assert TR.transcribe("v", lang="en") == "parakeet"
    assert TR.transcribe("v", lang="fr") == "whisper"
    assert TR.transcribe("v", backend="whisper") == "whisper"


def fake_download(content):
    def retrieve(url, dest, hook=None):
        open(dest, "wb").write(content)
    return retrieve


def test_a_download_with_the_wrong_checksum_is_deleted(tmp_path, monkeypatch):
    monkeypatch.setattr(TR.urllib.request, "urlretrieve", fake_download(b"not the model"))
    with pytest.raises(SystemExit, match="checksum"):
        TR._download("https://example.com/m.tar.bz2", str(tmp_path))
    assert list(tmp_path.iterdir()) == []


def test_a_download_with_the_right_checksum_is_unpacked(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    (src / "tokens.txt").write_text("a")
    archive = tmp_path / "m.tar.bz2"
    with tarfile.open(archive, "w:bz2") as t:
        t.add(src / "tokens.txt", arcname="model/tokens.txt")
    monkeypatch.setattr(TR.urllib.request, "urlretrieve", fake_download(archive.read_bytes()))
    monkeypatch.setattr(TR, "PARAKEET_SHA256", TR.sha256_file(str(archive)))
    dest = tmp_path / "cache"
    TR._download("https://example.com/m.tar.bz2", str(dest))
    assert (dest / "model" / "tokens.txt").read_text() == "a"
    assert [p.name for p in dest.iterdir()] == ["model"]


def test_whisper_backend_explains_a_missing_install(monkeypatch):
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    with pytest.raises(SystemExit, match="pip install faster-whisper"):
        TR.whisper("v.mp4")


def test_parakeet_tokens_become_timed_words(clip, tmp_path, monkeypatch):
    (tmp_path / "tokens.txt").write_text("")
    result = SimpleNamespace(tokens=[" Hel", "lo", " world."], timestamps=[0.1, 0.2, 0.5])
    rec = SimpleNamespace(create_stream=lambda: SimpleNamespace(accept_waveform=lambda *a: None, result=result),
                          decode_stream=lambda s: None)
    fake = SimpleNamespace(OfflineRecognizer=SimpleNamespace(from_transducer=lambda **k: rec))
    monkeypatch.setitem(sys.modules, "sherpa_onnx", fake)
    words = TR.parakeet(clip, model_dir=str(tmp_path))
    assert words == [{"w": "Hello", "s": 0.1, "e": 0.5}, {"w": "world.", "s": 0.5, "e": 0.88}]


def test_saved_files_keep_accents_readable(tmp_path):
    path = str(tmp_path / "talk.words.json")
    TR.save([w("Café"), w("déjà.")], path)
    assert "Café" in open(path, encoding="utf-8").read()
    assert (tmp_path / "talk.words.txt").read_text(encoding="utf-8") == "Café déjà.\n"
