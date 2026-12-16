import pytest

from segue import doctor
from segue import ffmpeg as FF


def fake(monkeypatch, **results):
    """Replace checks by name with (ok, detail, fix) results."""
    for name, res in results.items():
        monkeypatch.setattr(doctor, f"check_{name}", lambda res=res: res)
    monkeypatch.setattr(doctor, "REQUIRED", [(l, getattr(doctor, f"check_{n}")) for l, n in
                        [("Python", "python"), ("ffmpeg", "ffmpeg"),
                         ("Subtitles (libass)", "subtitles"), ("OpenCV", "opencv")]])
    monkeypatch.setattr(doctor, "MODELS", [(l, getattr(doctor, f"check_{n}")) for l, n in
                        [("Face model", "face_model"), ("Speech model", "speech_model")]])


GOOD = (True, "fine", "")


def all_good(**over):
    base = dict(python=GOOD, ffmpeg=GOOD, subtitles=GOOD, opencv=GOOD, face_model=GOOD, speech_model=GOOD)
    return {**base, **over}


def test_all_good_exits_zero(monkeypatch, capsys):
    fake(monkeypatch, **all_good())
    with pytest.raises(SystemExit) as e:
        doctor.run()
    assert e.value.code == 0
    assert "FAIL" not in capsys.readouterr().out


def test_missing_ffmpeg_fails_and_prints_the_fix(monkeypatch, capsys):
    fake(monkeypatch, **all_good(ffmpeg=(False, "not found", "install ffmpeg")))
    with pytest.raises(SystemExit) as e:
        doctor.run()
    out = capsys.readouterr().out
    assert e.value.code == 1
    assert "[FAIL] ffmpeg: not found" in out and "fix: install ffmpeg" in out


def test_models_not_yet_downloaded_is_not_a_failure(monkeypatch, capsys):
    fake(monkeypatch, **all_good(speech_model=(False, "not downloaded yet", "")))
    with pytest.raises(SystemExit) as e:
        doctor.run()
    assert e.value.code == 0
    assert "[todo] Speech model" in capsys.readouterr().out


def test_no_ffmpeg_anywhere_is_reported(monkeypatch):
    monkeypatch.delenv("SEGUE_FFMPEG", raising=False)
    monkeypatch.setattr(FF, "bundled", lambda: None)
    monkeypatch.setattr(FF.shutil, "which", lambda name: None)
    assert doctor.check_ffmpeg()[0] is False
    assert doctor.check_subtitles()[0] is False
