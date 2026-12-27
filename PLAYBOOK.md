# Playbook — Lyric Video + Upload YouTube (pelajaran dari proyek "Pelan-Pelan Tak Apa")

Dokumen ini merangkum semua jebakan nyata yang ditemui dan cara cepat menghindarinya.
Toolkit ada di `/root/Project/lagu/toolkit/` (audio alignment, uploader YouTube, template proyek).

## 1. Sebelum menyentuh kode (30 menit pertama)
- **Cek isi file audio dulu.** WAV bisa membawa tag ID3 di chunk `id3 `: `USLT` (lirik!), `APIC` (cover art), dan chunk `C2PA` (sumber AI, mis. "Created by Google Generative AI"). Jangan bertanya "mana liriknya" sebelum memeriksa file.
  - Ekstrak dengan Python: cari byte `id3 `, parse frame (`TIT2/TPE1/TYER/USLT/APIC`), simpan cover ke `/tmp/.../cover.jpg`.
- **Bedakan 3 sumber lirik:** (a) tempelan user, (b) tag USLT, (c) transkripsi nyanyian. Kalau beda, yang menang adalah **yang dinyanyikan** (di proyek ini: korus terakhir 4 baris, bukan 8). Konfirmasi ke user dengan bukti timestamp.
- **Probe audio:** `probe.py` + `loudness.py --measure-only` (jangan pakai mode tulis saat hanya ingin mengukur! `loudness.py` tanpa `--dry-run/--measure-only` langsung menulis file output). Catat durasi, LUFS, true peak, LRA, silence di awal/akhir.
- **Referensi video** (TikTok/IG/YouTube): resolve short-link dengan `curl -sIL`, unduh via `yt-dlp`, lalu bedah dengan `look.py --tiles` (contact sheet) + potongan `cut.py`. Ambil **prinsip** (ritme, hierarki, transisi), bukan menjiplak kulit/teks/aset. Catat konflik: referensi 9:16 cepat vs lagu balada 16:9 → ajukan pilihan ke user.
- **Grilling dulu**: kunci format, rasio, durasi, gaya, perilaku lirik, paket upload, disclosure AI. Tulis semua jawaban sebagai data, bukan asumsi saat coding.

## 2. Timing lirik
- Transkripsi: `faster-whisper` (model `small`, int8 CPU ≈ 4 menit untuk 3:16). **Jebakan:** `decode_audio` bisa error PyAV (`metadata_errors`) → decode sendiri via ffmpeg ke `f32le` 16 kHz mono (sudah dibungkus di `toolkit/audio/align_lyrics.py`).
- Whisper bisa memecah baris terakhir jadi 2 segmen → **merge**; jangan asumsikan 1 segmen = 1 baris.
- Alignment yang tahan salah ucap: cocokkan tiap baris lirik ke jendela kata Whisper dengan `difflib` (bukan hanya urutan segmen). Lihat `align_lyrics.py` — skor kecocokan < 0.62 ditandai untuk dicek manual.
- Turunkan timing halaman dari T (vokal mulai): `A = T - 0.12`, transisi `D = 0.56` (verse) / `0.48` (chorus) / `0.72` (bridge). Halaman berikutnya mulai bergerak `S = A_next - D_next`.

## 3. Gaya visual & aset
- **Token warna per tema** (CSS variables di `.sheet[data-theme=...]`: `--fg, --accent, --light, --mark, --dink`) membuat permintaan "ganti-ganti latar" jadi murah: cukup tambah `bg_<tema>.jpg` + blok CSS; semua teks/doodle ikut otomatis. Di proyek ini 8 tema (cream, sunrise, sage, sun, rose, sky, tomato, ink) jadi dalam hitungan menit.
- Latar tema **di-bake** jadi JPG 1920×1080 (gradien + mottle + fiber + grain) → nol biaya blend saat render.
- Cover art bisa dipecah jadi potongan halftone B&W bertepi robek (PIL: crop → grayscale → halftone dot grid → torn polygon mask) untuk "polaroid" yang relevan dengan lagu.
- Font: unduh woff2 latin saja dari Google Fonts CSS API (UA Chrome). Ukur lebar teks di **browser** (bukan hanya PIL — lebar Caveat beda jauh): `measure.mjs` mendeteksi OOB/overlap, `audit.mjs` mendeteksi teks yang melewati batas kanan 1878px.
- **Doodle SVG:** JANGAN pakai `vector-effect: non-scaling-stroke` + `pathLength=1` (dash pattern dihitung dalam px layar → garis putus-putus). Solusi: skalakan koordinat path ke viewBox berukuran pixel nyata (`scalePath(d, W, H)`), `stroke-width` dalam px, lalu dasharray = `path.getTotalLength()`. Animasi gambar: `strokeDashoffset` dari panjang → 0.

## 4. Engine HTML/GSAP (template di `toolkit/lyric-video-template/`)
- Halaman = satu dunia besar; kamera (`#world` transform) menyusuri `POS[n]`; **koordinat target titik di dalam halaman = POS + (xLokal - 960, yLokal - 540)** (lupa offset setengah kanvas = push-through nyasar ke papan kosong).
- `VIS` (cache display halaman) mulai dari `null`, bukan `true` — kalau tidak, halaman pertama tidak pernah di-`display:block`.
- **Jangan dobel offset**: `#wipeA { top:0 }` di CSS lalu GSAP `y:1160→-1900`. Kalau CSS `top` sudah 1160 dan GSAP juga menambah `y:1160`, gerakan meleset 1160px.
- Overlay layar: elemen dengan `z-index:1` tetap di atas `#world` (yang z-index:auto) walau dipindah urutan DOM → teks pertama tampak abu-abu & halaman gelap berkabut. Taruh light overlay di `z-index:0` (di bawah world) atau alpha sangat kecil. Hindari `mix-blend-mode` full-frame (mahal di software rendering).
- Animasi masuk yang dipakai: `slam` (expo.out), `rise`, `drop` (back.out), `stamp`, `script` (clip-path inset kiri→kanan), `type` (onUpdate slice teks), `draw` (doodle). Hindari `filter: blur()` per frame.
- Audio di player HTML: `<audio>` mengikuti `tl.time()`; mode `?clean=1` tanpa autoplay untuk render; jika autoplay diblokir, tunggu gesture pertama tanpa teks "klik untuk mulai".

## 5. QA sebelum render penuh (wajib, murah)
- `snap.mjs` (CDP screenshot, cepat) → contact sheet semua halaman (42) → periksa dengan mata; `measure.mjs` (overlap/OOB kotak DOM) + `audit.mjs` (batas kanan 1878px). Perbaiki naskah `gen.py` → `python3 build/gen.py` → ulangi.
- Snapshot ulang setelah perubahan global (overlay/tema) — bug "teks abu-abu" baru ketahuan setelah ganti tema.
- Cek frame transisi (push-through, tiap wipe: sebelum/saat menutup/sesudah cut) memastikan lembar penutup benar-benar menutupi layar saat kamera di-cut.
- Jangan gabung panggilan `read` file dengan tool yang membuat file itu di satu blok paralel (race → file not found).

## 6. Render final
- `build/render.mjs` (Chromium headless-shell + CDP `Page.captureScreenshot` JPEG q95 → pipe ffmpeg libx264 `-preset medium -crf 16 -pix_fmt yuv420p -profile:v high`, tag bt709, `scale=in_range=full:out_range=tv`).
- **Jangan** pakai `page.screenshot()` Playwright (0.7–2 dtk/frame); CDP langsung + headless-shell ≈ 2× lebih cepat. Tidak perlu menunggu 2 rAF setelah `OPENER.seek(t)`.
- Di mesin 1 core: 720p ≈ 2,3 fps; 1080p ≈ 0,9 fps → 3:16 = 5.889 frame ≈ 108 menit. Mulai render di background, kerjakan thumbnail/katalog selama menunggu.
- Preview cepat: potong segmen 540p `--preset veryfast --crf 20` lalu `join.py` (tanpa `--copy` karena AAC priming beda).
- Cek visual final: `look.py final.mp4 --tiles 4x3` + beberapa `--at`.

## 7. Audio final & cek platform
- Normalisasi audio final ke -14 LUFS dengan **true peak -2.2 dBTP** (bukan -1.0): encoder AAC menambah ±0.6 dB overshoot; target -1.0 dBTP akan gagal cek true peak (-0.3 dBTP).
- Alur: `loudness.py sumber.wav -I -14 --tp -2.2 -o audio_final.wav` → `audio.py audio_final.wav -o audio_final.m4a --bitrate 256k` → remux `-c:v copy -c:a copy` ke MP4 (tidak perlu render ulang video).
- `check.py final.mp4 --platform youtube`: harapkan PASS semua + 1 WARN subtitles (opsional; `.srt` diupload terpisah). FAIL true peak → ulangi langkah di atas.
- Ukuran: CRF 16 + grain ≈ 28 Mbps / 672 MB untuk 3:16 (valid, di bawah batas). Kalau ingin lebih ramping: CRF 19–20.

## 8. Upload YouTube via API
- **API key tidak bisa upload** — wajib OAuth 2.0 (Desktop app), scope `youtube.upload` + `youtube.force-ssl`. Cukup sekali per akun; token disimpan di `~/.config/yt-upload/token.json` (mode 600) dan dipakai ulang untuk video berikutnya.
- Alur disarankan (aman): user jalankan sendiri `auth-login` di terminal — server lokal `127.0.0.1:4153` menangkap redirect & menukar token otomatis; kode tidak pernah lewat chat/argumen. Fallback: `auth-url` → buka di browser → `auth-exchange` (prompt tersembunyi via stdin). **Jangan** minta user menempel kode OAuth di chat (temuan audit Snyk W007).
- **Upload 672 MB di koneksi tidak stabil**: chunk 1 MiB, `PUT Content-Range`, respons 308 berisi `range`; jika fetch error → `PUT Content-Range: bytes */total` untuk tanya posisi sesi, lanjut dari offset itu; sesi 404/410 → init ulang. (Implementasi: `toolkit/yt/yt-upload.mjs`.)
- **Update status:** selalu kirim ulang semua boolean (`embeddable:true, publicStatsViewable:true, license:'youtube', selfDeclaredMadeForKids:false`) — update parsial mereset `embeddable`/`publicStatsViewable` jadi false.
- `containsSyntheticMedia: true` dikirim di insert & update; **videos.list tidak mengembalikan field ini** → minta user cek centang "Altered or synthetic content" di Studio.
- Project Cloud baru (setelah 28 Jul 2020) belum diaudit → upload API bisa dipaksa private walau diminta public; jika `set-privacy public` tetap terbaca private, arahkan user: Studio → Edit → Visibility → Public (1 klik).
- Thumbnail via API bisa 403 kalau channel belum verifikasi nomor HP → pasang manual di Studio / verifikasi dulu.
- Subtitle: `captions.insert` multipart/related (JSON snippet + file SRT), language `id`, name `Bahasa Indonesia`.
- Verifikasi hasil: `videos.list part=status,processingDetails,contentDetails` (processingStatus `succeeded`, `hasCustomThumbnail`, `caption:true`) + cek https://www.youtube.com/oembed?url=... untuk memastikan publik.
- File hasil upload disimpan di `<manifest>.result.json` supaya tidak dobel upload; `--force` untuk upload ulang.

## 9. Aturan emas (ringkas)
1. Periksa file (metadata, lirik, C2PA) sebelum bertanya.
2. Fakta diukur, bukan ditebak: probe, loudness, ukur teks di browser, snapshot.
3. Data-driven: satu `gen.py` + token tema → perubahan global murah.
4. QA bertahap: snapshot → measure/audit → transisi → render penuh sekali.
5. Audio sebelum mux: target -14 LUFS / TP -2.2 pra-AAC; cek dengan `check.py`.
6. Upload: token bersama di `~/.config/yt-upload`, manifest JSON per video, chunk 1 MB resume, verifikasi status via API + oEmbed.
