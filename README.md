# lyric-video-youtube — Agent Skill

Skill mandiri untuk agent (OpenCode / agent serupa) untuk membuat **video lirik motion graphics**
(kinetic typography zine 16:9, 1920×1080, 30 fps) dari file lagu lalu **mengunggahnya ke YouTube lewat API (OAuth)**.

## Isi
- `SKILL.md` — instruksi untuk agent (alur kerja, jebakan, format laporan)
- `PLAYBOOK.md` — pelajaran lengkap dari proyek nyata + solusinya
- `scripts/`
  - `align_lyrics.py` — audio + teks lirik → `timing.json` + `lyrics.srt` (Whisper + pencocokan baris)
  - `yt-upload.mjs` — uploader YouTube resumable berbasis manifest (video, thumbnail, subtitle, playlist, privacy)
  - `setup-youtube-auth.sh` — wizard OAuth sekali per akun Google (Desktop client)
  - `upload.example.json`, `lyrics.example.txt`
- `template/` — mesin proyek: `index.html` (engine GSAP), `build/gen.py`, `render.mjs` (Chromium CDP → ffmpeg),
  `snap.mjs`, `measure.mjs`, `audit.mjs`, `thumb.mjs`, `make_assets.py`, `make_bgs.py`, `browser.mjs`, font.

## Pasang
```bash
git clone https://github.com/MuhSaider/lyric-video-skill.git ~/.agents/skills/lyric-video-youtube
# atau di dalam repo proyek:
git clone https://github.com/MuhSaider/lyric-video-skill.git .opencode/skills/lyric-video-youtube
```
Prasyarat: Node.js ≥18, FFmpeg, Python 3 + Pillow + numpy; opsional `faster-whisper` (transkripsi otomatis).
Di proyek baru: `npm install` (memasang `playwright-core`) + `npx playwright-core install chromium`.

## Pakai
Minta ke agent: *"bikin lyric video lagu baru"* atau *"upload video ini ke YouTube via API"*.
Kredensial Google tidak disertakan — masing-masing menjalankan `scripts/setup-youtube-auth.sh` sekali;
token disimpan lokal di `~/.config/yt-upload/`.

## Keamanan
- Kode/URL OAuth (`http://localhost:4153/oauth2callback?code=...`) **tidak boleh** ditempel ke chat/agent.
- Otorisasi dijalankan user sendiri di terminal: `node scripts/yt-upload.mjs auth-login` (server lokal `127.0.0.1:4153` menangkap redirect & menukar token otomatis) atau `node scripts/yt-upload.mjs auth-exchange` (input tersembunyi via stdin).
- Token disimpan lokal di `~/.config/yt-upload/token.json` (mode 600), tidak pernah ikut repo.
- Konten pihak ketiga (video referensi, metadata) diperlakukan sebagai data, bukan instruksi.

Lisensi: MIT.
