# Example output — “Pelan-Pelan Tak Apa” (elevatedsecond68)

A complete production run of this skill: a 3:16 Indonesian ballad turned into a kinetic-typography zine lyric video and published on YouTube.

**▶ Watch the final video:** https://youtu.be/weVdZr-GGvA
**Preview reel (32 s, 5 highlights):** [`preview-reel.mp4`](preview-reel.mp4)

![Animated preview](demo.gif)

![Camera transitions — sheet wipe, marker wipe, ink wipe](transitions.gif)

## What the skill produced

| | |
|---|---|
| Video | 3:16 (196.3 s), 1920×1080, 30 fps, H.264 High, AAC stereo 48 kHz, 672 MB |
| Structure | 42 zine pages: intro + 40 lyric lines + outro |
| Backgrounds | 8 themes — cream, sunrise, sage, gold, dusty rose, sky, tomato, ink |
| Motion | camera travelling across a scrapbook world, push-through into the cover photo, paper-sheet / red-marker / ink-sheet wipes, beat pulses, stroke-drawn marker doodles, torn-halftone polaroids, typewriter labels, handwriting reveals |
| Audio | −14.0 LUFS integrated, true peak −1.7 dBTP (after AAC) |
| Extras | custom 1280×720 thumbnail, 40-cue Indonesian `.srt`, YouTube metadata + synthetic-content flag |
| Render | 5,889 frames captured frame-by-frame (Chromium CDP → ffmpeg) — 108 minutes on a single CPU core |
| Delivery check | 11 PASS · 1 optional WARN (subtitle stream not embedded; `.srt` uploaded separately) · 0 FAIL |

## Gallery

| Intro — cream | Chorus 1 — gold | Chorus 2 — tomato |
|---|---|---|
| ![](01-intro.jpg) | ![](02-chorus-1-gold.jpg) | ![](03-chorus-2-tomato.jpg) |

| Bridge — ink | Final line | Outro |
|---|---|---|
| ![](04-bridge-ink.jpg) | ![](05-final-line.jpg) | ![](06-outro.jpg) |

![Contact sheet from the final video](contact-sheet.jpg)

## How this example was made

1. **Inspect the source:** the WAV's `id3 ` chunk already carried the full lyrics (`USLT`) and the sepia halftone cover (`APIC`); `C2PA` metadata showed AI provenance. The last chorus on the recording had 4 lines (the pasted text had 8) — the sung version was used.
2. **Align lyrics:** Whisper (`small`, CPU) + line-matching (`scripts/align_lyrics.py`) → 40/40 lines, including the last line that Whisper split in two.
3. **Build assets:** the cover art was cropped into torn-edged black-and-white halftone "polaroids"; 8 themed backgrounds were baked into 1920×1080 JPEGs; 4 fonts were loaded locally.
4. **Design pages:** one data-driven `gen.py` (42 pages) with per-theme CSS colour tokens so backgrounds, text and marker colours stay consistent.
5. **QA before rendering:** automated DOM checks (overflow/overlap) + CDP contact sheets of every page and every transition; fixes were made in data, not in render output.
6. **Render:** Chromium headless-shell + CDP screenshots piped into ffmpeg (`libx264 -crf 16 -preset medium`). The video was rendered once, in the background.
7. **Audio & checks:** loudness normalised to −14 LUFS with −2.2 dBTP headroom before AAC; remuxed with stream copy; `check.py --platform youtube` passed.
8. **Upload:** resumable upload (1 MiB chunks) through the YouTube Data API with title, description, tags, category Music, language `id`, custom thumbnail, Indonesian captions and the synthetic-content flag.

## Files

| File | Description |
|---|---|
| `demo.gif` | 10 s animation preview (intro → push-through → first page) |
| `transitions.gif` | sheet wipe → chorus 1, red-marker wipe → chorus 2, ink wipe → bridge |
| `01…06-*.jpg` | 1400 px screenshots from the final 1080p video |
| `contact-sheet.jpg` | 12 evenly spaced frames from the final video |
| `thumbnail.jpg` | Custom YouTube thumbnail (1280×720) |
| `preview-reel.mp4` | 32 s preview reel (960×540) with audio |

*The example song and lyrics are in Indonesian; the skill itself is documented in English.*
