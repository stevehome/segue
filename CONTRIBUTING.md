# Contributing to segue

Thanks for helping! segue is meant to stay small, readable and useful to non-developers.

## Getting set up

```bash
git clone https://github.com/SophieLucassen/segue && cd segue
uv sync                       # installs segue and the test tools
uv run pytest                 # run from this folder (the project root)
uv run segue path/to/any-talk.mov --theme examples/theme.example.json -y
```

The tests make their own tiny test videos with segue's bundled ffmpeg, so nothing else is needed.

## Where things live

| File | What it does |
| --- | --- |
| `segue/cli.py` | Commands, flags and the guided questions |
| `segue/theme.py` | The brand theme and the setup interview |
| `segue/transcribe.py` | Speech to timed words (Parakeet or Whisper) |
| `segue/captions.py` | Splitting words into subtitles, the `.ass` look, `.srt` export |
| `segue/framing.py` | Face finding, shot planning and auto-zoom |
| `segue/cards.py` | Logo, title, name tag and end card graphics |
| `segue/render.py` | Putting it together with ffmpeg |
| `.claude/skills/segue/SKILL.md` | The Claude Code skill |

## Ground rules

- Never commit footage or transcripts of real people. Test on your own clips locally.
- Keep the default output looking good with zero configuration.
- Plain language in prompts and errors: many users are marketers, not developers.
- Add a test in `tests/` when you change caption splitting or shot planning.
