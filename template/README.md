# Template — Lyric Video Zine (16:9, 1920×1080, 30 fps)

A battle-tested copy of the engine behind a complete lyric-video project. Scripts are portable:
Chromium is located automatically by `build/browser.mjs` (override with `RENDER_BROWSER=/path/to/chrome`).

## Prerequisites (once per machine)
- Node.js ≥ 18 + npm, FFmpeg, Python 3 with Pillow + numpy
- `npm install` in the project folder (installs `playwright-core`)
- Browser: `npx playwright-core install chromium` (or rely on an installed Chrome/Chromium)
- Optional (Whisper transcription): `pip install faster-whisper fonttools brotli`

## Files
- `index.html` — runtime engine: page world + camera + transitions (sheet wipe, marker wipe, ink wipe, push-through) + beat pulses + audio + `?debug=1` / `?clean=1`. Reads data from `assets/data.js` (`window.LIRIK`).
- `build/gen.py` — a complete **reference example** of page specs (text, photos, doodles, labels, camera). Rewrite the page section for each new song; reuse the helpers (`Page.txt/lbl/ph/dd/setcam`, HAL dedupe, SRT output). The example text is from the original Indonesian song — replace it with your own lyrics.
- `build/make_assets.py` — paper/shadow textures + torn halftone cut-outs from `assets/cover.jpg` / `assets/art-src.jpg` (edit `crops`).
- `build/make_bgs.py` — 1920×1080 theme backgrounds + dark board (edit `THEMES`).
- `build/timing.py` — legacy example of building timing from a Whisper transcript (the general tool is `../scripts/align_lyrics.py`).
- `build/render.mjs` — final render: `node build/render.mjs --from 0 --to <duration> --out out/final_raw.mp4 --w 1920 --h 1080 --fps 30 --fmt jpeg --q 95 --crf 16 --preset medium --audio assets/audio.m4a`
- `build/snap.mjs` — key-frame snapshots: `--times 1,9.6,... --out DIR --prefix p`
- `build/measure.mjs`, `build/audit.mjs` — automated layout QA (overlaps / out-of-canvas) in the browser.
- `build/thumb.mjs` (+ `out/thumb.html`) — 1280×720 thumbnail screenshot.
- `build/browser.mjs` — portable Chromium executable resolver.
- `build/fonts/*.ttf` — fonts used to measure text widths in Python (PIL).
- `assets/` is not shipped: copy it from an existing project or regenerate it (theme backgrounds, cut-outs, fonts from Google Fonts, the song audio, `vendor-gsap.min.js`).

## Per-song checklist
1. `assets/` (theme backgrounds, cut-outs, fonts, audio, GSAP).
2. `build/timing.json` (from `scripts/align_lyrics.py`).
3. `build/gen.py` — page content and `THEME_OF`.
4. `out/thumb.html`, `out/description.txt`, `upload.json`.
