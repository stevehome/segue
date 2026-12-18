<div align="center">

# Segue

### Free, open-source AI video editor for talk clips: auto subtitles, auto-zoom and your branding, in one command.

Turn a keynote, panel, webinar, podcast or interview clip into a vertical video for LinkedIn,
Instagram Reels, TikTok and YouTube Shorts. Word-timed captions that read on any background,
auto-reframing that follows the speaker, your logo, title, name tag and end card.
Runs on your own laptop. No uploads, no subscription, no watermark.

[![GitHub stars](https://img.shields.io/github/stars/SophieLucassen/segue?style=social)](https://github.com/SophieLucassen/segue/stargazers)
[![MIT licence](https://img.shields.io/badge/licence-MIT-F6D764)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB)](https://www.python.org/)
[![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill%20included-D97757)](#use-it-with-claude-code)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](CONTRIBUTING.md)
[![Follow Sophie on LinkedIn](https://img.shields.io/badge/LinkedIn-Sophie%20Lucassen-0A66C2?logo=linkedin&logoColor=white)](https://www.linkedin.com/in/sophie-lucassen/)

[Quick start](#quick-start) · [What you get](#what-you-get) · [Claude Code skill](#use-it-with-claude-code) · [Theme file](#your-theme-file) · [FAQ](#faq)

<img src="docs/hero.png" alt="A landscape phone clip of a speaker turned into a 4:5 and a 9:16 social video with auto subtitles and auto-zoom" width="100%">

**If Segue saves you an hour of editing, please ⭐ star the repo. It's how other marketers find it.**

</div>

## Why

If you run events, you know the problem. You film great speakers, and most of that footage never
gets posted, because turning a 2 minute clip into something people actually watch on LinkedIn or
Instagram takes an hour of editing.

Segue does that hour for you, like the paid caption and clipping apps do, except it's free,
open source and your footage never leaves your machine. Give it a clip, answer a few questions about your brand (once),
and get back a vertical video with word-timed subtitles, punch-in zooms, a hook title, a name tag
and an end card. It grew out of real event comms work: it was built to edit the speaker videos for
a six-week AI festival, then cleaned up and opened up for everyone.

## What you get

<img src="docs/anatomy.png" alt="Hook title, name tag, word-timed subtitles, auto-zoom and end card" width="100%">

- **Subtitles that work on anything.** Centred white text with a soft shadow and halo, so they stay
  readable on bright walls, windows and dark stages. Optionally, the word being spoken lights up in
  your brand colour.
- **Auto-zoom and reframing.** It finds the speaker's face, reframes a landscape clip for vertical,
  and punches in between sentences so a static shot feels edited. Clips that already have cuts
  are fine: every shot gets its own framing.
- **Your brand, every time.** Logo, colours, font, end card headline and link live in one small
  theme file that it builds for you by asking questions.
- **Every format from one run.** 4:5 for LinkedIn and Instagram, 9:16 for Reels, TikTok and
  Stories, 1:1 and 16:9.
- **A caption file too.** An `.srt` for LinkedIn and YouTube's own accessible captions.
- **Private by default.** Transcription runs on your machine. Nothing is uploaded.

## Quick start

**On a Mac, without a terminal:** download [`install/Segue.command`](install/Segue.command) and
double-click it. The first time, macOS may refuse to open a downloaded file: right-click it, choose
Open, then Open again. It installs what segue needs (no Python required), checks that everything is
ready, and opens segue in your browser. Run it again any time to open segue again; it updates segue first, and carries on with the version you have if you're offline. Finished videos go
in `~/Movies/segue`.

**Or from a terminal.** You need Python 3.10+. ffmpeg comes with segue, so there is nothing else to install. On a Mac:

```bash
brew install pipx
pipx install git+https://github.com/SophieLucassen/segue
segue talk.mov
```

That's it. The first run asks for your brand details and saves them; after that it only asks about
the video (title, speaker name and role). The first transcription downloads a speech model once
(about 640 MB).

**On Windows, without a terminal:** download [`install/Segue.bat`](install/Segue.bat) and double-click it.
If SmartScreen warns about it, choose More info, then Run anyway. It does the same as the Mac one: installs
what segue needs, checks everything is ready, updates segue, and opens it in your browser.

Windows and Linux from a terminal: `pip install git+https://github.com/SophieLucassen/segue`, then the same
`segue talk.mov`.

The video can be anywhere: give its path, and the results go in a `segue-out` folder next to it (and opens it when you ran it in a terminal and answered the questions)
(or wherever `--out` says).

### Try it in 60 seconds

The repo includes a 40-second sample clip, so you can see a result before using your own footage.
From the project folder:

```bash
segue examples/sample-clip.mp4 --theme examples/theme.example.json \
  --title "Why this still matters" --name "Bill Clinton" --role "42nd President" -y
```

It writes a branded 4x5 video, a strip of stills and the captions to `examples/segue-out/`. That took
28 seconds on a MacBook once the speech model was downloaded. The very first run also downloads
the model (about 640 MB), so run `segue setup` first if you want that out of the way.

### Check your setup

```bash
segue doctor    # checks ffmpeg, subtitles and the face finder, and says how to fix anything missing
segue setup     # downloads the face and speech models now (about 640 MB), instead of on first use
```

To use your own ffmpeg instead of the bundled one, set `SEGUE_FFMPEG` to its path. It needs the
`ass` filter (libass) to draw subtitles; `segue doctor` tells you if it doesn't have it.

Want to see a finished theme first? [`examples/theme.example.json`](examples/theme.example.json) is
the one used for the screenshots on this page:

```bash
segue talk.mov --theme examples/theme.example.json
```

## It asks you for what it needs

<img src="docs/guided.png" alt="The guided terminal setup and the Claude Code skill asking for a logo and brand colour" width="100%">

No config files to learn. Run `segue` with nothing else and it walks you through it: which
video, your logo, your brand colour, subtitle style, zoom style, end card, title and speaker.
Your answers are saved in `~/.config/segue/default.json`, so the next video is one command,
whichever folder you run it from. (A `segue-theme.json` in the current folder is still used if
there is no default.)

Need more than one look? Run `segue init`: it asks for a brand name, then your logo, colours, font,
subtitle style and end card, and saves them as `~/.config/segue/<name>.json` with a copy of your logo
and font beside it, so the brand keeps working if the originals move. Pick a brand with
`--brand NAME`, and see what you have with `segue brands`.

## Use it with Claude Code

This repo ships a [Claude Code](https://claude.com/claude-code) skill in
[`.claude/skills/segue`](.claude/skills/segue/SKILL.md). Open the repo in Claude Code (or copy
that folder into `~/.claude/skills/` to use it anywhere) and just say:

> Make a LinkedIn video from ~/Desktop/keynote.mov

Claude will ask for your logo and colours, transcribe the clip, point out misheard names and
brands, suggest hook titles taken from what the speaker actually said, render the video, check the
preview and offer tweaks in plain English ("bigger subtitles", "calmer zooms").

## Subtitle styles

<img src="docs/styles.png" alt="Clean, highlight and box subtitle styles" width="100%">

## Your theme file

`segue init` creates it by asking questions, or copy
[`examples/theme.example.json`](examples/theme.example.json):

```json
{
  "brand": "Segment",
  "logo": "segment-logo.png",
  "logo_end": null,
  "logo_white": false,
  "logo_corner": "top-left",
  "colors": { "accent": "#F6D764", "dark": "#070B0A", "text": "#FFFFFF" },
  "font": "fonts/SpaceGrotesk-Bold.ttf",
  "captions": { "style": "highlight", "position": "auto", "size": 1.0, "uppercase": false },
  "zoom": { "mode": "punch", "strength": 1.2 },
  "end_card": { "headline": "We're a Guernsey-based marketing studio for the tech industry", "cta": "segment.gg", "seconds": 3 }
}
```

| Setting | What it does |
| --- | --- |
| `brand` | Your brand or event name. Shown on the end card when there is no logo. |
| `logo` | PNG/JPG/WebP shown in the corner and on the end card. Transparent PNG looks best. |
| `logo_white` | Recolours the logo white so a dark logo still shows on footage. |
| `logo_end` | A different logo for the end card, if you have one. |
| `logo_corner` | `top-left`, `top-right`, `bottom-left` or `bottom-right`. |
| `colors.accent` | Highlighted words, title blocks, role tag and end card link. |
| `colors.text` | Subtitle text colour. White by default. |
| `colors.dark` | End card and name tag background. |
| `font` | Path to your brand's `.ttf` or `.otf`. Leave `null` for the bundled Inter. |
| `captions.style` | `clean`, `highlight`, `box`, or `off` for no subtitles. |
| `captions.position` | `auto` keeps subtitles clear of app buttons, or a number like `0.75` (fraction of the height). |
| `captions.size` | `1.15` for bigger subtitles, `0.9` for smaller. |
| `captions.uppercase` | `true` for ALL CAPS subtitles. |
| `captions.max_lines` | `1` or `2` lines per caption (default 2). |
| `captions.max_seconds` | Longest a caption stays on screen (default 3). Lower means fewer words at a time. |
| `zoom.mode` | `punch` (quick cuts in and out), `smooth` (eased) or `off` (reframing only). |
| `zoom.strength` | How tight the punch-in is. `1.2` is 20% closer. |
| `end_card.headline` | The line under the logo, e.g. "Join us at the next one". |
| `end_card.cta` | A link or call to action, shown in your accent colour. |
| `end_card.seconds` | `0` for no end card. |

## Options

```text
segue VIDEO [options]

  --title TEXT         hook title for the first 3 seconds
  --name, --role TEXT  name tag
  --platform NAME      linkedin (4x5), reels or tiktok (9x16); comma separated for several
  --formats LIST       exact shapes instead: 4x5,9x16,1x1,16x9 (default 4x5)
  --style STYLE        clean | highlight | box
  --zoom MODE          punch | smooth | off
  --start, --end SEC   use part of the clip (default: first word to last word)
  --fix HEARD=RIGHT    correct a misheard word everywhere, e.g. --fix "meet-up=meetup"
                       (in a terminal, segue also lists unusual words after transcribing and asks)
  --focus X,Y          frame a fixed point instead of tracking faces
  --theme FILE         use this brand theme file
  --preview            quick look at the styling: the first 6 seconds plus the end card, first format only
  --verbose            show everything ffmpeg says (to find out why a render failed)
  --brand NAME         use NAME.json from ./themes, ./examples or ~/.config/segue
  --lang CODE          non-English speech (needs the Whisper extra, see the FAQ)
  --out DIR            where to save (default: segue-out next to the video)
  -y                   never ask questions (for scripts and Claude)

segue init               set up a new brand, or change an existing one
segue transcribe VIDEO   transcript only, to check names before rendering
segue brands             list the brands you can use with --brand, and where they are
segue doctor             check that everything segue needs is installed
segue setup [-y]         download the face and speech models now
segue ui [--port N]       a web page on this computer: drop in a video, pick a brand, press Make
```

Without `-y`, segue asks for the title, speaker name and role if you didn't give them. With `-y`,
or when it isn't running in a terminal (scripts, Claude), it doesn't ask and says which of
`--title`, `--name` and `--role` were left out.

The transcript is saved as `segue-out/<video>.words.json`. Fix any word there and run again; it
won't re-transcribe.

## Tips for great results

- **Film vertical, or film in 4K.** Reframing a 1080p landscape clip for 9:16 means zooming in a
  lot. A vertical phone clip or 4K footage stays sharp.
- **Get close to the speaker's voice.** A clip-on mic or a phone near the lectern gives far better
  transcripts than the back of the room.
- **Leave a second at each end.** The tool trims to the first and last word and keeps the speaker's
  natural ending, fading the audio only under the final dissolve.
- **Hook titles: short and specific.** "Three things we got wrong about AI" beats "Panel highlights".

## How it works

1. **Transcribe** with NVIDIA's Parakeet model running locally via sherpa-onnx (English), or Whisper
   for other languages. You get every word with its timing.
2. **Find the speaker** by sampling two frames a second with OpenCV's face detector, preferring
   big, sharp faces (so a blurry reflection or a poster doesn't steal the frame).
3. **Plan shots** at sentence ends and at any cuts already in the footage: wide, tight, medium,
   each centred on the face.
4. **Render** the reframed frames, then let ffmpeg and libass add the logo, title, name tag,
   subtitles and end card, with loudness levelled to social media norms.

Everything is about 1,000 lines of readable Python in [`segue/`](segue). Hack away.

## FAQ

**Is it really free?** Yes. MIT licence, no account, no watermark, no usage limits.

**Does my footage leave my computer?** No. The only downloads are the speech and face models, once, and both are checked against a fixed checksum. See [SECURITY.md](SECURITY.md).

**What about languages other than English?** Install the Whisper extra (`pipx install "segue-video[whisper] @ git+https://github.com/SophieLucassen/segue"`)
and pass `--lang fr` (or any language Whisper supports).

**Can it cut out the "ums" and pauses?** Not yet. It's the top item on the roadmap below.

**Do I need a GPU?** No. A recent laptop renders roughly in real time per format.

## Roadmap

Ideas welcome, and these are great first contributions:

- [ ] Remove filler words and long pauses automatically
- [ ] Pick the best 30 to 60 seconds from a long talk
- [ ] Two-speaker interviews (follow whoever is talking)
- [ ] Optional background music with ducking under speech
- [ ] B-roll and slide cutaways
- [ ] Animated word pop-in subtitle style
- [ ] Drag-and-drop desktop app

## Segue vs doing it by hand

| | Editing by hand | Subscription caption apps | Segue |
| --- | --- | --- | --- |
| Word-timed subtitles | 30+ minutes | ✅ | ✅ |
| Auto-zoom and vertical reframing | Keyframe by keyframe | Some | ✅ |
| Your own font, logo, colours, end card | ✅ | Some, on paid plans | ✅ saved once in a theme file |
| Footage stays on your computer | ✅ | ❌ uploaded | ✅ |
| Cost | Your time | Monthly fee | Free, MIT |
| Scriptable and works with Claude Code | ❌ | ❌ | ✅ |

## Contributing

Issues and pull requests are very welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

If Segue saved you an afternoon, a ⭐ really helps other people find it.

## Credits

- Speech recognition: [NVIDIA Parakeet TDT 0.6B v2](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2)
  (CC-BY-4.0), run with [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (Apache-2.0).
- Face detection: [OpenCV](https://opencv.org/) and [YuNet](https://github.com/opencv/opencv_zoo) (MIT).
- Typeface: [Inter](https://rsms.me/inter/) by Rasmus Andersson (SIL Open Font Licence), bundled.
- Example theme typeface: [Space Grotesk](https://github.com/floriankarsten/space-grotesk) (SIL Open Font Licence).
- Screenshot photos: [Unsplash](https://unsplash.com) (Unsplash Licence). The people in them are
  not affiliated with this project.
- Sample clip: an excerpt of "President Clinton's Speech on Affirmative Action", uploaded by the
  Clinton Presidential Library to [Wikimedia Commons](https://commons.wikimedia.org/) as public
  domain. The speaker is not affiliated with this project.
- Rendering: [ffmpeg](https://ffmpeg.org/) with libass, supplied by
  [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) (its builds are GPL-licensed).

## Who made this

Segue is made by [Sophie Lucassen](https://www.linkedin.com/in/sophie-lucassen/) at
[Segment](https://segment.gg), a Guernsey-based marketing studio for the tech industry. We built
it to edit event speaker videos, then opened it up.

Say hi or share what you made with it [on LinkedIn](https://www.linkedin.com/in/sophie-lucassen/).
If you need help with programme comms, content or a website, visit [segment.gg](https://segment.gg).

## Licence

[MIT](LICENSE) © Sophie Lucassen. The Segment name and logo in `examples/` are Segment's own and
are only there as an example: please swap in your own brand.
