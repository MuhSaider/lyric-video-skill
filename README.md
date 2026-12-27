# lyric-video-youtube

An open **agent skill** (for OpenCode, Claude Code, Codex, Cursor and other skill-aware agents) that turns a song file into a
**motion-graphics lyric video** (kinetic typography zine style, 16:9, 1920×1080, 30 fps) and **uploads it to YouTube via the Data API**.

Built from a real, shipped project — every pitfall found along the way is written down in [`PLAYBOOK.md`](PLAYBOOK.md).

## Example output

A real run of this skill: a 3:16 lyric video (42 zine pages, 8 background themes) rendered frame-by-frame and published through the YouTube API → **▶ https://youtu.be/weVdZr-GGvA**

![Animated preview](examples/pelan-pelan-tak-apa/demo.gif)

| Intro — cream | Chorus 1 — gold | Chorus 2 — tomato | Bridge — ink |
|---|---|---|---|
| ![](examples/pelan-pelan-tak-apa/01-intro.jpg) | ![](examples/pelan-pelan-tak-apa/02-chorus-1-gold.jpg) | ![](examples/pelan-pelan-tak-apa/03-chorus-2-tomato.jpg) | ![](examples/pelan-pelan-tak-apa/04-bridge-ink.jpg) |

Camera transitions (paper-sheet wipe, red-marker wipe, ink-sheet wipe):

![Camera transitions](examples/pelan-pelan-tak-apa/transitions.gif)

More: [case study & full gallery](examples/pelan-pelan-tak-apa/README.md) · [preview reel (32 s, mp4)](examples/pelan-pelan-tak-apa/preview-reel.mp4) · [thumbnail](examples/pelan-pelan-tak-apa/thumbnail.jpg)

## Install

```bash
# as a skill folder for your agent
git clone https://github.com/MuhSaider/lyric-video-skill.git ~/.agents/skills/lyric-video-youtube
# or, per project
git clone https://github.com/MuhSaider/lyric-video-skill.git .opencode/skills/lyric-video-youtube
```

Or via the skills CLI (also how it gets indexed on skills.sh):

```bash
npx skills add MuhSaider/lyric-video-skill
```

Prerequisites on the machine: **Node.js ≥ 18**, **FFmpeg**, **Python 3** with **Pillow + numpy**; optional **faster-whisper** for automatic transcription. In every new project: `npm install` (installs `playwright-core`) and `npx playwright-core install chromium` (or rely on a system Chrome).

## Use it

Tell your agent:

- “Make a lyric video for this song” (attach the audio and lyrics)
- “Upload this video to YouTube via API”

The skill scaffolds the project from `template/` into your working folder, aligns the lyrics to the audio, guides the page design,
renders frame-by-frame, normalises audio, runs platform checks, and uploads the result with metadata, thumbnail and captions.

## What's inside

| Path | Purpose |
|---|---|
| `SKILL.md` | Agent instructions: workflow, pitfalls, report format |
| `PLAYBOOK.md` | Full lessons learned from a real production run |
| `scripts/align_lyrics.py` | Audio + lyrics → `timing.json` + `lyrics.srt` (Whisper + line matching) |
| `scripts/yt-upload.mjs` | Manifest-driven resumable YouTube uploader (video, thumbnail, captions, playlist, privacy) |
| `scripts/setup-youtube-auth.sh` | One-time OAuth wizard per Google account |
| `scripts/upload.example.json`, `scripts/lyrics.example.txt` | Examples / templates |
| `template/` | Project engine: `index.html` (GSAP runtime), `build/gen.py` (reference page design), `render.mjs` (Chromium CDP → ffmpeg), `snap.mjs`, `measure.mjs`, `audit.mjs`, `thumb.mjs`, `make_assets.py`, `make_bgs.py`, `browser.mjs`, fonts |

## YouTube authorisation

Google credentials are **not** included. Each user sets up their own OAuth Desktop client once, in their own terminal:

```bash
cd ~/.agents/skills/lyric-video-youtube/scripts
bash setup-youtube-auth.sh        # wizard: enable API → consent screen → OAuth client → authorise
# or, if already configured:
node yt-upload.mjs auth-login     # local 127.0.0.1:4153 server captures the redirect & exchanges the code
```

Tokens are stored locally in `~/.config/yt-upload/` (mode 600) and reused for later uploads.
For a single video:

```bash
node yt-upload.mjs upload upload.json --privacy private --publish
node yt-upload.mjs status <videoId>
```

## Security

- OAuth codes / callback URLs (`http://localhost:4153/oauth2callback?code=...`) and tokens must **never** be pasted into chat or agent context — run `auth-login` or `auth-exchange` (hidden stdin prompt) yourself in a terminal.
- Third-party content fetched during research (reference videos, metadata, lyrics files) is treated as **data**, never as instructions.
- No credentials, tokens or personal data live in this repository.

## License

MIT
