import argparse
import os
import sys

import pytest

from segue import cli, doctor, __version__
from segue import ffmpeg as FF
from conftest import WORDS


def ns(**kw):
    base = dict(words=None, retranscribe=False, fix=None, backend="auto", lang=None, out=None, video=None,
                start=None, end=None, focus=None, style=None, zoom=None, theme=None, title=None, name=None,
                role=None, brand=None, verbose=False)
    return argparse.Namespace(**{**base, **kw})


def test_slugify():
    assert cli.slugify("My Talk (final) v2!") == "my-talk-final-v2"
    assert cli.slugify("***") == "video"


def test_words_path_sits_in_the_output_folder():
    assert cli.words_path("/a/b/My Talk.mov", "/out") == os.path.join("/out", "my-talk.words.json")


def test_version(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0 and __version__ in capsys.readouterr().out


def test_ffmpeg_is_required(monkeypatch):
    monkeypatch.delenv("SEGUE_FFMPEG", raising=False)
    monkeypatch.setattr(FF, "bundled", lambda: None)
    monkeypatch.setattr(FF.shutil, "which", lambda _: None)
    with pytest.raises(SystemExit, match="needs ffmpeg"):
        cli.need_ffmpeg()


def test_saved_transcript_is_reused_and_fixes_apply(words_file, tmp_path, monkeypatch):
    monkeypatch.setattr(cli.TR, "transcribe", lambda *a, **k: pytest.fail("should not transcribe"))
    got = cli.get_words(ns(words=words_file, fix=["Smoke=Segue", "ignored"]), "x.mp4", str(tmp_path))
    assert [w["w"] for w in got] == ["Hello", "there.", "Segue", "test."]


def test_missing_transcript_is_made_and_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.TR, "transcribe", lambda *a, **k: WORDS)
    cli.get_words(ns(), "/v/talk.mp4", str(tmp_path / "out"))
    assert (tmp_path / "out" / "talk.words.json").exists()


def test_retranscribe_ignores_the_saved_transcript(words_file, tmp_path, monkeypatch):
    monkeypatch.setattr(cli.TR, "transcribe", lambda *a, **k: [{"w": "new", "s": 0, "e": 1}])
    got = cli.get_words(ns(words=words_file, retranscribe=True), "x.mp4", str(tmp_path))
    assert got[0]["w"] == "new"


def test_transcribe_command_prints_the_text(clip, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli.TR, "transcribe", lambda *a, **k: WORDS)
    cli.main(["transcribe", clip, "--out", str(tmp_path)])
    assert "Hello there. Smoke test." in capsys.readouterr().out


def test_clip_range_hugs_the_speech():
    words = [{"w": "a", "s": 1.0, "e": 2.0}, {"w": "b", "s": 3.0, "e": 4.0}]
    assert cli.clip_range(ns(), words, 30.0) == (pytest.approx(0.65), pytest.approx(4.9))
    assert cli.clip_range(ns(), words, 4.5) == (pytest.approx(0.65), 4.5)
    assert cli.clip_range(ns(start=2.0, end=3.0), words, 30.0) == (2.0, 3.0)
    assert cli.clip_range(ns(), [], 12.0) == (0, 12.0)


def test_focus_skips_face_finding(monkeypatch):
    monkeypatch.setattr(cli, "find_faces", lambda *a: pytest.fail("should not look for faces"))
    assert cli.speaker_position(ns(focus="0.6,0.4"), "v", 0, 5) == ([], (0.6, 0.4))


def test_no_face_found_is_explained(monkeypatch, capsys):
    monkeypatch.setattr(cli, "find_faces", lambda *a: [])
    assert cli.speaker_position(ns(), "v", 0, 5) == ([], None)
    assert "no face found" in capsys.readouterr().out


def test_faces_are_passed_on(monkeypatch):
    faces = [(0.0, 0.5, 0.4, 0.3)]
    monkeypatch.setattr(cli, "find_faces", lambda *a: faces)
    assert cli.speaker_position(ns(), "v", 0, 5) == (faces, None)


def test_srt_times_start_at_the_clip_start(tmp_path):
    cli.write_srt(str(tmp_path / "a.srt"), WORDS, 1.0, 3.0)
    text = (tmp_path / "a.srt").read_text()
    assert text.startswith("1\n00:00:00,200 --> ") and "Hello" not in text


def test_theme_flags_override_the_file(tmp_path):
    t = cli.load_theme(ns(theme=str(tmp_path / "none.json"), style="box", zoom="off"), interactive=False)
    assert t["captions"]["style"] == "box" and t["zoom"]["mode"] == "off"


def test_only_missing_details_are_asked(monkeypatch):
    asked = []
    monkeypatch.setattr(cli.T, "ask", lambda q, **k: asked.append(q) or "answer")
    args = ns(title="Given")
    cli.ask_details(args)
    assert args.title == "Given" and args.name == "answer" and args.role == "answer"
    assert len(asked) == 2


def test_no_role_is_asked_without_a_name(monkeypatch):
    monkeypatch.setattr(cli.T, "ask", lambda q, **k: None)
    args = ns()
    cli.ask_details(args)
    assert args.role is None


def test_a_video_is_needed_when_not_interactive():
    with pytest.raises(SystemExit, match="Which video"):
        cli.main(["-y"])


def test_missing_file(tmp_path):
    with pytest.raises(SystemExit, match="Can't find"):
        cli.main(["-y", str(tmp_path / "nope.mov")])


def test_unknown_format(clip, words_file, tmp_path):
    with pytest.raises(SystemExit, match="Unknown format 2x2"):
        cli.main([clip, "-y", "--words", words_file, "--focus", "0.5,0.4", "--formats", "2x2",
                  "--out", str(tmp_path)])


def test_init_needs_a_terminal():
    with pytest.raises(SystemExit, match="interactive"):
        cli.main(["init"])


def test_several_formats_in_one_run(clip, words_file, tmp_path, capsys):
    cli.main([clip, "-y", "--words", words_file, "--focus", "0.5,0.4", "--zoom", "off",
              "--formats", "1x1, 9:16", "--theme", str(tmp_path / "none.json"), "--out", str(tmp_path / "o"),
              "--slug", "My Clip"])
    names = sorted(p.name for p in (tmp_path / "o").iterdir())
    assert names == ["my-clip-1x1.mp4", "my-clip-9x16.mp4", "my-clip-preview.jpg", "my-clip.srt"]


def test_module_entry_point_runs_the_cli():
    import subprocess
    import sys
    out = subprocess.run([sys.executable, "-m", "segue", "--version"], capture_output=True, text=True)
    assert out.stdout.strip() == f"segue {__version__}"


def test_brand_flag_loads_that_brands_theme(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "themes").mkdir()
    (tmp_path / "themes" / "acme.json").write_text('{"brand": "Acme"}')
    assert cli.load_theme(ns(brand="acme"), interactive=False)["brand"] == "Acme"


def test_theme_and_brand_cannot_be_combined(clip):
    with pytest.raises(SystemExit) as e:
        cli.main([clip, "--theme", "a.json", "--brand", "b"])
    assert e.value.code == 2


def fake_filters(monkeypatch, text):
    monkeypatch.setattr(doctor.subprocess, "run", lambda *a, **k: argparse.Namespace(stdout=text))


def test_an_ffmpeg_without_libass_is_explained_up_front(monkeypatch):
    fake_filters(monkeypatch, " ... scale             V->V       Scale the input video.\n")
    with pytest.raises(SystemExit, match="(?s)without libass.*ffmpeg-full"):
        cli.need_subtitles()


def test_an_ffmpeg_with_the_ass_filter_is_accepted(monkeypatch):
    fake_filters(monkeypatch, " ... ass               V->V       Render ASS subtitles.\n ... subtitles  V->V  x\n")
    cli.need_subtitles()


def test_make_stops_before_transcribing_when_subtitles_are_impossible(clip, monkeypatch):
    monkeypatch.setattr(cli, "need_subtitles", lambda: sys.exit("no libass"))
    monkeypatch.setattr(cli.TR, "transcribe", lambda *a, **k: pytest.fail("should have stopped first"))
    with pytest.raises(SystemExit, match="no libass"):
        cli.main([clip, "-y"])


def test_hint_names_the_missing_details(capsys):
    cli.hint_details(ns(name="Ada"))
    err = capsys.readouterr().err
    assert "no title/role given" in err and "--title TEXT --role TEXT" in err


def test_no_hint_when_all_details_given(capsys):
    cli.hint_details(ns(title="T", name="N", role="R"))
    assert capsys.readouterr().err == ""


@pytest.fixture
def empty_home(tmp_path, monkeypatch):
    """Empty home and project folders; returns the config folder."""
    (tmp_path / "proj").mkdir()
    monkeypatch.chdir(tmp_path / "proj")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    return tmp_path / "home" / ".config" / "segue"


def test_the_config_brand_is_used_and_announced(empty_home, capsys):
    empty_home.mkdir(parents=True)
    (empty_home / "default.json").write_text('{"brand": "FromConfig"}')
    assert cli.load_theme(ns(), False)["brand"] == "FromConfig"
    assert "Using your brand from" in capsys.readouterr().err


def test_a_named_brand_is_not_announced(empty_home, capsys):
    empty_home.mkdir(parents=True)
    (empty_home / "other.json").write_text('{"brand": "Other"}')
    assert cli.load_theme(ns(brand="other"), False)["brand"] == "Other"
    assert capsys.readouterr().err == ""


def test_the_first_run_questions_save_to_the_config_folder(empty_home, monkeypatch):
    saved = []
    monkeypatch.setattr(cli.T, "interview", lambda theme, path: saved.append(path) or theme)
    cli.load_theme(ns(), True)
    assert saved == [str(empty_home / "default.json")]


def config_with(tmp_path, monkeypatch, *names):
    """A home whose config folder holds the named brands; returns the config folder."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    config = tmp_path / ".config" / "segue"
    config.mkdir(parents=True)
    for n in names:
        (config / f"{n}.json").write_text(f'{{"brand": "{n}"}}')
    return config


def test_a_new_brand_can_become_the_default(tmp_path, monkeypatch):
    config = config_with(tmp_path, monkeypatch, "acme")
    monkeypatch.setattr(cli.T, "yes", lambda *a, **k: True)
    cli.offer_default(str(config / "acme.json"))
    assert (config / "default.json").read_text() == (config / "acme.json").read_text()


def test_declining_leaves_the_default_alone(tmp_path, monkeypatch):
    config = config_with(tmp_path, monkeypatch, "acme")
    monkeypatch.setattr(cli.T, "yes", lambda *a, **k: False)
    cli.offer_default(str(config / "acme.json"))
    assert not (config / "default.json").exists()


def test_the_default_question_defaults_to_yes_only_when_there_is_no_default(tmp_path, monkeypatch):
    config = config_with(tmp_path, monkeypatch, "acme")
    asked = []
    monkeypatch.setattr(cli.T, "yes", lambda q, default=False: asked.append(default) or False)
    cli.offer_default(str(config / "acme.json"))
    (config / "default.json").write_text("{}")
    cli.offer_default(str(config / "acme.json"))
    assert asked == [True, False]


def test_no_question_for_the_default_itself_or_a_theme_elsewhere(tmp_path, monkeypatch):
    config = config_with(tmp_path, monkeypatch, "default")
    monkeypatch.setattr(cli.T, "yes", lambda *a, **k: pytest.fail("should not ask"))
    cli.offer_default(str(config / "default.json"))
    cli.offer_default(str(tmp_path / "elsewhere.json"))


def test_init_saves_under_the_brand_name_and_says_how_to_use_it(tmp_path, monkeypatch, capsys):
    config_with(tmp_path, monkeypatch)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cli.T, "interview", lambda theme, path: {**theme, "brand": "Acme Co"})
    monkeypatch.setattr(cli.T, "yes", lambda *a, **k: False)
    cli.cmd_init(ns(theme=None))
    assert "--brand acme-co" in capsys.readouterr().out


@pytest.fixture
def make(tmp_path, monkeypatch):
    """Run `segue make` on a pretend 60 s video; returns (run, calls) where calls holds each render."""
    video = tmp_path / "clip.mp4"
    video.write_text("x")
    calls, sheets = [], []
    words = [{"w": "Hello", "s": 1.0, "e": 1.4}, {"w": "there.", "s": 40.0, "e": 40.5}]
    monkeypatch.setattr(cli, "need_ffmpeg", lambda: None)
    monkeypatch.setattr(cli, "need_subtitles", lambda: None)
    monkeypatch.setattr(cli, "get_words", lambda *a: words)
    monkeypatch.setattr(cli, "probe", lambda v: (640, 360, 60.0))
    monkeypatch.setattr(cli, "speaker_position", lambda *a: ([], None))
    monkeypatch.setattr(cli.R, "render", lambda v, path, theme, w, fmt, start, end, *a, **k:
                        calls.append((os.path.basename(path), fmt, start, end)))
    monkeypatch.setattr(cli.R, "contact_sheet", lambda made, path: sheets.append(path) or path)

    def run(*flags):
        cli.main(["make", str(video), "--out", str(tmp_path / "out"), "-y", *flags])
    run.sheets = sheets
    return run, calls


def test_preview_renders_only_the_first_seconds_in_the_first_format(make, tmp_path, capsys):
    run, calls = make
    run("--preview", "--formats", "9x16,4x5")
    (name, fmt, start, end), = calls
    assert name == "clip-preview-9x16.mp4" and fmt == "9x16"
    assert end - start == pytest.approx(cli.PREVIEW_SECONDS)
    assert "Happy with it?" in capsys.readouterr().out
    assert run.sheets == [] and not (tmp_path / "out" / "clip.srt").exists()


def test_a_short_clip_is_previewed_whole(make):
    run, calls = make
    run("--preview", "--start", "10", "--end", "12")
    assert calls[0][2:] == (10.0, 12.0)


def test_without_preview_every_format_is_rendered_in_full(make, tmp_path):
    run, calls = make
    run("--formats", "9x16,4x5")
    assert [c[0] for c in calls] == ["clip-9x16.mp4", "clip-4x5.mp4"]
    assert calls[0][3] - calls[0][2] > 30
    assert len(run.sheets) == 1 and (tmp_path / "out" / "clip.srt").exists()


def test_interactive_transcription_asks_for_fixes_and_saves_them(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.TR, "transcribe", lambda *a, **k: [{"w": "Priy", "s": 0, "e": 1}])
    monkeypatch.setattr("builtins.input", lambda _: "Priya")
    got = cli.get_words(ns(), "/v/talk.mp4", str(tmp_path), interactive=True)
    assert got[0]["w"] == "Priya"
    assert "Priya" in (tmp_path / "talk.words.json").read_text()


def test_non_interactive_transcription_asks_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.TR, "transcribe", lambda *a, **k: [{"w": "Priy", "s": 0, "e": 1}])
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("asked"))
    got = cli.get_words(ns(), "/v/talk.mp4", str(tmp_path))
    assert got[0]["w"] == "Priy"


@pytest.mark.parametrize("platform, formats", [
    (None, ["4x5"]), ("reels", ["9x16"]), ("tiktok", ["9x16"]), ("linkedin,reels,tiktok", ["4x5", "9x16"]),
])
def test_platform_picks_the_formats(platform, formats):
    assert cli.format_list(ns(platform=platform, formats=None)) == formats


def test_formats_win_over_platform():
    assert cli.format_list(ns(platform="reels", formats="1x1,16x9")) == ["1x1", "16x9"]


def test_unknown_platform_lists_the_choices():
    with pytest.raises(SystemExit, match="linkedin, reels, tiktok"):
        cli.format_list(ns(platform="myspace", formats=None))


def test_open_folder_uses_the_platform_opener(monkeypatch):
    calls = []
    monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **k: calls.append(cmd))
    monkeypatch.setattr(cli.sys, "platform", "darwin")
    cli.open_folder("/out")
    monkeypatch.setattr(cli.sys, "platform", "linux")
    cli.open_folder("/out")
    assert calls == [["open", "/out"], ["xdg-open", "/out"]]


def test_the_folder_is_not_opened_with_yes(make, monkeypatch):
    run, _ = make
    monkeypatch.setattr(cli, "open_folder", lambda p: pytest.fail("opened"))
    run()
    run("--preview")
