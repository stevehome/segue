"""segue: turn a talk clip into a branded social video.

  segue                       guided mode: asks for everything it needs
  segue talk.mov              make a video (asks only for what's missing)
  segue init                  set up or change your brand theme
  segue transcribe talk.mov   just the transcript, to check names and spellings first
  segue doctor                check that everything segue needs is installed
  segue brands                list the brands you can use with --brand
  segue setup                 download the models now, so the first video doesn't wait
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

from . import __version__
from . import brands as B
from . import doctor as D
from . import ffmpeg as FF
from . import setup as S
from . import ui as UI
from . import render as R
from . import review as RV
from . import theme as T
from . import transcribe as TR
from .brands import slugify
from .captions import to_srt
from .framing import find_faces, probe



PLATFORMS = {"linkedin": "4x5", "reels": "9x16", "tiktok": "9x16"}
PREVIEW_SECONDS = 6  # long enough for the title, then the name tag (which starts 3.5 s in)


def need_ffmpeg():
    if not FF.found():
        sys.exit(f"segue needs ffmpeg.\n  {D.FFMPEG_HELP}")


def need_subtitles():
    """Some ffmpeg builds (e.g. Homebrew's plain `ffmpeg`) can't draw subtitles: say so up front."""
    if not D.ffmpeg_has_ass():
        sys.exit(f"Your ffmpeg was built without libass, so it can't draw subtitles.\n  {D.FFMPEG_HELP}")


def words_path(video, out):
    return os.path.join(out, slugify(os.path.splitext(os.path.basename(video))[0]) + ".words.json")


def get_words(args, video, out, interactive=False):
    path = args.words or words_path(video, out)
    if os.path.exists(path) and not getattr(args, "retranscribe", False):
        print(f"Using transcript {path}")
        with open(path, encoding="utf-8") as f:
            words = json.load(f)
    else:
        print("Transcribing...")
        words = TR.transcribe(video, args.backend, lang=args.lang)
        os.makedirs(out, exist_ok=True)
        if interactive:
            words = TR.apply_fixes(words, RV.ask_fixes(words))
        TR.save(words, path)
        print(f"  saved {path} (fix any word there and run again)")
    fixes = dict(f.split("=", 1) for f in (args.fix or []) if "=" in f)
    return TR.apply_fixes(words, fixes)


def cmd_transcribe(args):
    need_ffmpeg()
    out = args.out or os.path.dirname(os.path.abspath(args.video))
    args.retranscribe = True
    words = get_words(args, args.video, out)
    print("\n" + " ".join(w["w"] for w in words))


def offer_default(path):
    """After `init`: offer to make this brand the one used when none is named."""
    default = os.path.join(os.path.expanduser(B.CONFIG_DIR), "default.json")
    path = os.path.abspath(path)
    if os.path.dirname(path) != os.path.dirname(default) or path == default:
        return
    if T.yes("Make this your default brand, used when you name none?", default=not os.path.exists(default)):
        shutil.copyfile(path, default)
        print(f"  Copied to {default}\n")


def cmd_init(args):
    if not sys.stdin.isatty():
        sys.exit("init is interactive: run it in a terminal, or copy examples/theme.example.json")
    start = T.load(args.theme) if args.theme else T.merge(T.DEFAULT, {})
    t = T.interview(start, args.theme)
    if not args.theme:
        offer_default(B.path_for(t["brand"]))
        print(f"  Use it with: segue VIDEO --brand {slugify(t['brand'], 'brand')}\n")


def load_theme(args, interactive):
    path = args.theme or (B.find(args.brand) if args.brand else B.default_path())
    if not (args.theme or args.brand) and os.path.exists(path):
        print(f"Using your brand from {path}", file=sys.stderr)
    theme = T.load(path)
    if not os.path.exists(path) and interactive:
        theme = T.interview(theme, path)
    if args.style:
        theme["captions"]["style"] = args.style
    if args.zoom:
        theme["zoom"]["mode"] = args.zoom
    return theme


def ask_details(args):
    """Fill in title, name and role from the user, for any not given on the command line."""
    print("\nAbout this video (Enter to skip any):")
    if args.title is None:
        args.title = T.ask("Title shown at the start, e.g. 'Three lessons from rolling out AI'", optional=True)
    if args.name is None:
        args.name = T.ask("Speaker's name", optional=True)
    if args.name and args.role is None:
        args.role = T.ask("Speaker's role and company", optional=True)


def hint_details(args):
    """Tell a non-interactive user which optional details they left out."""
    missing = [f"--{k} TEXT" for k in ("title", "name", "role") if getattr(args, k) is None]
    if missing:
        print(f"Note: no {'/'.join(m[2:-5] for m in missing)} given; add {' '.join(missing)} to include them.",
              file=sys.stderr)


def clip_range(args, words, length):
    """Start and end seconds: as given, else tight around the first and last word."""
    start = args.start if args.start is not None else max(0.0, (words[0]["s"] - 0.35) if words else 0)
    end = args.end if args.end is not None else min(length, (words[-1]["e"] + 0.9) if words else length)
    return start, end


def speaker_position(args, video, start, end):
    """(faces, focus): a manual --focus wins, otherwise detect faces."""
    if args.focus:
        return [], tuple(float(v) for v in args.focus.split(","))
    print("Finding the speaker...")
    faces = find_faces(video, start, end - start)
    if not faces:
        print("  no face found, framing the centre (use --focus 0.6,0.4 to choose a spot)")
    return faces, None


def write_srt(path, words, start, end):
    rel = [dict(w, s=w["s"] - start, e=w["e"] - start) for w in words if start <= w["s"] < end]
    with open(path, "w", encoding="utf-8") as f:
        f.write(to_srt(rel))


def format_list(args):
    """--formats if given, else the formats for --platform, else 4x5."""
    if args.formats:
        return args.formats.split(",")
    names = [p.strip() for p in (args.platform or "linkedin").split(",")]
    for n in names:
        if n not in PLATFORMS:
            sys.exit(f"Unknown platform {n!r}. Choose from: {', '.join(PLATFORMS)}")
    return list(dict.fromkeys(PLATFORMS[n] for n in names))


def open_folder(path):
    """Show the folder in Finder, Explorer or the file manager."""
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", path], check=False)


def cmd_make(args):
    need_ffmpeg()
    formats = format_list(args)[:1] if args.preview else format_list(args)
    need_subtitles()
    interactive = sys.stdin.isatty() and not args.yes
    if not args.video:
        if not interactive:
            sys.exit("Which video? segue path/to/talk.mov")
        print("\nsegue: let's make a video.\n")
        args.video = T.ask("Path to your video (you can drag the file into this window)",
                           check=T._file)
    video = os.path.abspath(os.path.expanduser(args.video))
    if not os.path.exists(video):
        sys.exit(f"Can't find {video}")
    theme = load_theme(args, interactive)
    if interactive:
        ask_details(args)
    else:
        hint_details(args)

    out = args.out or os.path.join(os.path.dirname(video), "segue-out")
    os.makedirs(out, exist_ok=True)
    words = get_words(args, video, out, interactive)
    _, _, length = probe(video)
    start, end = clip_range(args, words, length)
    if args.preview:
        end = min(end, start + PREVIEW_SECONDS)
    faces, focus = speaker_position(args, video, start, end)
    base = slugify(args.slug or os.path.splitext(os.path.basename(video))[0])
    made = []
    for fmt in formats:
        fmt = fmt.strip().replace(":", "x")
        if fmt not in R.FORMATS:
            sys.exit(f"Unknown format {fmt}. Choose from {', '.join(R.FORMATS)}")
        path = os.path.join(out, f"{base}{'-preview' if args.preview else ''}-{fmt}.mp4")
        R.render(video, path, theme, words, fmt, start, end, args.title, args.name, args.role,
                 faces=faces, focus=focus, verbose=args.verbose)
        made.append(path)
    if args.preview:
        print(f"\nPreview (the first {PREVIEW_SECONDS} seconds, then the end card):\n  {made[0]}\n"
              "Happy with it? Run again without --preview.")
        return open_folder(out) if interactive else None
    sheet = R.contact_sheet(made[0], os.path.join(out, f"{base}-preview.jpg"))
    srt = os.path.join(out, f"{base}.srt")
    write_srt(srt, words, start, end)
    print("\nDone:")
    for p in made + [sheet, srt]:
        print("  " + p)
    if interactive:
        open_folder(out)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmds = {"make", "init", "transcribe", "doctor", "setup", "brands", "ui"}
    if not argv or (argv[0] not in cmds and argv[0] not in ("-h", "--help", "--version")):
        argv = ["make"] + argv
    ap = argparse.ArgumentParser(prog="segue", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"segue {__version__}")
    sub = ap.add_subparsers(dest="cmd")

    def common(p):
        p.add_argument("--out", help="output folder (default: segue-out next to the video)")
        p.add_argument("--backend", default="auto", choices=["auto", "parakeet", "whisper"])
        p.add_argument("--lang", help="language code, e.g. fr. Non-English uses whisper")
        p.add_argument("--words", help="use this transcript (.words.json) instead of transcribing")
        p.add_argument("--fix", action="append", metavar="HEARD=RIGHT",
                       help="correct a word everywhere, e.g. --fix voter=rota (repeatable)")

    m = sub.add_parser("make", help="make a video")
    m.add_argument("video", nargs="?")
    common(m)
    which = m.add_mutually_exclusive_group()
    which.add_argument("--theme", help="brand theme file (default: ~/.config/segue/default.json, else ./segue-theme.json)")
    which.add_argument("--brand", help="brand by name: uses NAME.json from ./themes, ./examples or ~/.config/segue")
    m.add_argument("--title")
    m.add_argument("--name", help="speaker's name")
    m.add_argument("--role", help="speaker's role")
    m.add_argument("--platform", help="where it's going: linkedin (4x5), reels or tiktok (9x16); comma separated")
    m.add_argument("--formats", help="exact shapes instead: any of 4x5,9x16,1x1,16x9, comma separated")
    m.add_argument("--style", choices=["clean", "highlight", "box"], help="subtitle style")
    m.add_argument("--zoom", choices=["punch", "smooth", "off"], help="auto-zoom mode")
    m.add_argument("--start", type=float, help="start time in seconds (default: just before the first word)")
    m.add_argument("--end", type=float, help="end time in seconds (default: just after the last word)")
    m.add_argument("--focus", help="frame this point instead of tracking faces: x,y as fractions, e.g. 0.6,0.4")
    m.add_argument("--slug", help="base name for output files")
    m.add_argument("--retranscribe", action="store_true", help="ignore a saved transcript")
    m.add_argument("--preview", action="store_true",
                   help=f"quick check of the look: the first {PREVIEW_SECONDS} seconds and the end card, first format only")
    m.add_argument("--verbose", action="store_true", help="show everything ffmpeg says")
    m.add_argument("-y", "--yes", action="store_true", help="never ask questions (for scripts and Claude)")
    m.set_defaults(fn=cmd_make)
    i = sub.add_parser("init", help="set up your brand theme")
    i.add_argument("--theme")
    i.set_defaults(fn=cmd_init)
    t = sub.add_parser("transcribe", help="transcribe only")
    t.add_argument("video")
    common(t)
    t.set_defaults(fn=cmd_transcribe)
    ui = sub.add_parser("ui", help="make videos from a web page on this computer")
    ui.add_argument("--port", type=int, default=0, help="port to listen on (default: any free one)")
    ui.add_argument("--no-browser", action="store_true", help="just print the link")
    ui.set_defaults(fn=lambda args: UI.serve(main, PLATFORMS, args.port, not args.no_browser))
    d = sub.add_parser("doctor", help="check that everything segue needs is installed")
    d.set_defaults(fn=lambda args: D.run())
    br = sub.add_parser("brands", help="list the brands you can use with --brand")
    br.set_defaults(fn=lambda args: B.show())
    u = sub.add_parser("setup", help="download the face and speech models now")
    u.add_argument("-y", "--yes", action="store_true", help="don't ask first")
    u.set_defaults(fn=lambda args: S.run(args.yes))
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
