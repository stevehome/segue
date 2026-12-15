"""Accents and other non-ASCII text must survive on systems whose default encoding isn't UTF-8 (Windows)."""
import json
import os
import subprocess
import sys

WORDS = [{"w": "Café", "s": 0.2, "e": 0.5}, {"w": "déjà.", "s": 0.6, "e": 1.0},
         {"w": "naïve", "s": 1.2, "e": 1.6}, {"w": "Zoë.", "s": 1.7, "e": 2.2}]
NOT_UTF8 = {"PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0", "LC_ALL": "C"}


def test_a_full_run_with_accents_in_a_non_utf8_locale(clip, tmp_path):
    words = tmp_path / "words.json"
    words.write_text(json.dumps(WORDS, ensure_ascii=False), encoding="utf-8")
    args = [clip, "-y", "--words", str(words), "--focus", "0.5,0.4", "--zoom", "off",
            "--theme", str(tmp_path / "none.json"), "--out", str(tmp_path / "out")]
    done = subprocess.run([sys.executable, "-c", f"from segue import cli; cli.main({args!r})"],
                          env={**os.environ, **NOT_UTF8}, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-800:]
    assert "Café déjà." in (tmp_path / "out" / "clip.srt").read_text(encoding="utf-8")
