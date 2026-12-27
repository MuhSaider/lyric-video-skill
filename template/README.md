# Template — Lyric Video Zine (16:9, 1920×1080, 30 fps)

Salinan mesin proyek "Pelan-Pelan Tak Apa" yang sudah teruji. Skrip sudah portabel
(Chromium dicari otomatis lewat `build/browser.mjs`; set `RENDER_BROWSER=/path/ke/chrome` bila perlu).

## Prasyarat (sekali per komputer)
- Node.js ≥ 18 + npm, FFmpeg, Python 3 + Pillow + numpy
- `npm install` di folder proyek (memasang `playwright-core`)
- Browser: `npx playwright-core install chromium` (atau andalkan Chrome/Chromium yang sudah ada)
- Opsional (transkripsi Whisper): `pip install faster-whisper fonttools brotli`

## Peta file
- `index.html` — engine runtime: dunia halaman + kamera + transisi (sheet wipe, marker wipe, ink wipe, push-through) + pulse ketukan + audio + `?debug=1` / `?clean=1`. Data dari `assets/data.js` (`window.LIRIK`).
- `build/gen.py` — contoh lengkap spesifikasi halaman (teks, foto, doodle, label, kamera). **Ditulis ulang per lagu**; helper (`Page.txt/lbl/ph/dd/setcam`, dedupe HAL, SRT) dipakai ulang.
- `build/make_assets.py` — tekstur + bayangan + potongan halftone dari cover (atur `crops`).
- `build/make_bgs.py` — latar tema 1920×1080 + papan gelap (edit `THEMES`).
- `build/timing.py` — contoh pembuatan timing dari transkrip Whisper (versi umum: `<skill>/scripts/align_lyrics.py`).
- `build/render.mjs` — render final: `node build/render.mjs --from 0 --to <durasi> --out out/final_raw.mp4 --w 1920 --h 1080 --fps 30 --fmt jpeg --q 95 --crf 16 --preset medium --audio assets/audio.m4a`
- `build/snap.mjs` — snapshot frame kunci: `--times 1,9.6,... --out DIR --prefix p`
- `build/measure.mjs`, `build/audit.mjs` — QA tata letak (overlap / keluar kanvas) di browser.
- `build/thumb.mjs` (+ `out/thumb.html`) — thumbnail 1280×720.
- `build/browser.mjs` — pencari executable Chromium portabel.
- `build/fonts/*.ttf` — font untuk mengukur lebar teks di Python (PIL).
- `assets/` tidak disertakan: salin dari proyek lama, atau hasilkan ulang (`make_*.py`, font dari Google Fonts, audio dari lagu).

## Yang perlu diganti per lagu
1. `assets/` (bg tema, cutout, font, audio, `vendor-gsap.min.js`).
2. `build/timing.json` (dari `scripts/align_lyrics.py`).
3. `build/gen.py` — isi tiap halaman & `THEME_OF`.
4. `out/thumb.html`, `out/description.txt`, `upload.json`.
