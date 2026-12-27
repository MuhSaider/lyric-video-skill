#!/usr/bin/env node
// yt-upload.mjs — generic YouTube uploader (OAuth 2.0 + YouTube Data API v3), robust di koneksi jelek.
//
// Sekali per akun Google (jalankan SENDIRI di terminal Anda — kode OAuth tidak boleh lewat chat/argumen):
//   node yt-upload.mjs auth-login            (disarankan: server lokal 127.0.0.1:4153 menangkap redirect & menukar token otomatis)
//   node yt-upload.mjs auth-url              (cetak URL persetujuan saja)
//   node yt-upload.mjs auth-exchange         (baca URL redirect/kode dari stdin tersembunyi, lalu tukar jadi token)
//
// Per video (manifest JSON, lihat upload.example.json):
//   node yt-upload.mjs upload upload.json [--privacy private|unlisted|public] [--publish] [--force]
//   node yt-upload.mjs whoami
//   node yt-upload.mjs status <videoId>
//   node yt-upload.mjs set-privacy <videoId> public|private|unlisted
//
// Kredensial disimpan di ~/.config/yt-upload/ (bisa dioverride env YT_UPLOAD_HOME), mode 600.
import { readFile, writeFile, open, stat, mkdir } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import crypto from 'node:crypto';
import os from 'node:os';
import path from 'node:path';

const HOME = process.env.YT_UPLOAD_HOME || path.join(os.homedir(), '.config', 'yt-upload');
const CLIENT_FILE = path.join(HOME, 'oauth-client.json');
const TOKEN_FILE = path.join(HOME, 'token.json');
const STATE_FILE = path.join(HOME, 'state.json');
const REDIRECT_URI = 'http://localhost:4153/oauth2callback';
const SCOPES = ['https://www.googleapis.com/auth/youtube.upload', 'https://www.googleapis.com/auth/youtube.force-ssl'];
const CHUNK = 1024 * 1024; // 1 MiB (kelipatan 256 KiB)

const args = process.argv.slice(2);
const cmd = args[0];
function die(msg) { console.error('ERROR: ' + msg); process.exit(1); }
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
async function ensureHome() { await mkdir(HOME, { recursive: true, mode: 0o700 }); }
async function saveJson(file, obj, mode = 0o600) { await ensureHome(); await writeFile(file, JSON.stringify(obj, null, 1), { mode }); }

async function loadClient() {
  if (!existsSync(CLIENT_FILE)) die(`File OAuth client belum ada di ${CLIENT_FILE}.\nJalankan wizard: bash setup-youtube-auth.sh  (atau taruh JSON OAuth Desktop app di sana).`);
  const j = JSON.parse(await readFile(CLIENT_FILE, 'utf8'));
  const c = j.installed || j.web || j;
  if (!c.client_id || !c.client_secret) die('oauth-client.json tidak berisi client_id/client_secret.');
  return { id: c.client_id, secret: c.client_secret };
}

async function api(url, opts = {}) {
  try {
    const r = await fetch(url, opts);
    const text = await r.text();
    let json = null; try { json = text ? JSON.parse(text) : null; } catch {}
    return { ok: r.ok, status: r.status, json, text, headers: r.headers };
  } catch (e) {
    return { netErr: true, text: e && e.cause ? (e.cause.code || e.cause.message || e.message) : String(e) };
  }
}

async function accessToken() {
  if (!existsSync(TOKEN_FILE)) die('Belum ada token. Jalankan: node yt-upload.mjs auth-url lalu auth-exchange "<url redirect>".');
  const tok = JSON.parse(await readFile(TOKEN_FILE, 'utf8'));
  if (tok.access_token && tok.expiry && Date.now() < tok.expiry - 60000) return tok.access_token;
  if (!tok.refresh_token) die('Token tidak punya refresh_token. Ulangi auth-url → auth-exchange (pastikan prompt=consent).');
  const c = await loadClient();
  const r = await api('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ client_id: c.id, client_secret: c.secret, refresh_token: tok.refresh_token, grant_type: 'refresh_token' }) });
  if (r.netErr || !r.ok) die('Refresh token gagal: ' + (r.text || 'jaringan').slice(0, 300));
  tok.access_token = r.json.access_token; tok.expiry = Date.now() + (r.json.expires_in || 3600) * 1000;
  await saveJson(TOKEN_FILE, tok);
  return tok.access_token;
}

async function cmdAuthUrl() {
  const c = await loadClient();
  const verifier = crypto.randomBytes(48).toString('base64url');
  const challenge = crypto.createHash('sha256').update(verifier).digest('base64url');
  const state = crypto.randomBytes(16).toString('hex');
  await saveJson(STATE_FILE, { verifier, state, redirect_uri: REDIRECT_URI, created: Date.now() });
  const u = new URL('https://accounts.google.com/o/oauth2/v2/auth');
  for (const [k, v] of Object.entries({ client_id: c.id, redirect_uri: REDIRECT_URI, response_type: 'code', scope: SCOPES.join(' '), access_type: 'offline', prompt: 'consent', state, code_challenge: challenge, code_challenge_method: 'S256' })) u.searchParams.set(k, v);
  console.log(u.toString());
}

async function readHidden(promptText) {
  const { stdin, stdout } = process;
  if (!stdin.isTTY) { // pipa / non-interaktif: baca seluruh stdin
    const chunks = []; for await (const c of stdin) chunks.push(c);
    return Buffer.concat(chunks).toString('utf8').trim();
  }
  return new Promise((resolve) => {
    stdout.write(promptText);
    stdin.setRawMode(true); stdin.resume(); stdin.setEncoding('utf8');
    let buf = '';
    const onData = (ch) => {
      for (const c of ch) {
        if (c === '\u0003') { stdout.write('\n'); process.exit(130); }
        else if (c === '\r' || c === '\n') { stdin.setRawMode(false); stdin.pause(); stdin.removeListener('data', onData); stdout.write('\n'); resolve(buf.trim()); return; }
        else if (c === '\u007f' || c === '\b') { if (buf.length) { buf = buf.slice(0, -1); stdout.write('\b \b'); } }
        else { buf += c; stdout.write('*'); }
      }
    };
    stdin.on('data', onData);
  });
}

async function exchangeCode(input) {
  let code = String(input).trim(), gotState = null;
  if (/^https?:\/\//i.test(code)) {
    const u = new URL(code); code = u.searchParams.get('code') || ''; gotState = u.searchParams.get('state');
    if (u.searchParams.get('error')) die('Google menolak otorisasi: ' + u.searchParams.get('error'));
  }
  if (!code) die('Kode otorisasi tidak ditemukan di input.');
  const st = JSON.parse(await readFile(STATE_FILE, 'utf8'));
  if (gotState && st.state && gotState !== st.state) die('State tidak cocok — ulangi auth-url / auth-login.');
  const c = await loadClient();
  const r = await api('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ code, client_id: c.id, client_secret: c.secret, redirect_uri: st.redirect_uri || REDIRECT_URI, grant_type: 'authorization_code', code_verifier: st.verifier }) });
  if (r.netErr || !r.ok) die('Gagal menukar kode: ' + (r.text || '').slice(0, 400));
  if (!r.json.refresh_token) console.error('PERINGATAN: tidak ada refresh_token — ulangi auth-login/auth-url bila refresh nanti gagal.');
  await saveJson(TOKEN_FILE, { refresh_token: r.json.refresh_token, access_token: r.json.access_token, expiry: Date.now() + (r.json.expires_in || 3600) * 1000, scope: r.json.scope, obtained: new Date().toISOString() });
  console.log('Token tersimpan di ' + TOKEN_FILE + ' (mode 600).');
}

async function cmdAuthExchange() {
  // Kode/URL TIDAK diterima dari argumen (biar tidak tersimpan di shell history) dan TIDAK boleh dari chat.
  const input = await readHidden('Tempel URL redirect / kode otorisasi (tersembunyi): ');
  await exchangeCode(input);
}

async function cmdAuthLogin() {
  const http = await import('node:http');
  const c = await loadClient();
  const verifier = crypto.randomBytes(48).toString('base64url');
  const challenge = crypto.createHash('sha256').update(verifier).digest('base64url');
  const state = crypto.randomBytes(16).toString('hex');
  await saveJson(STATE_FILE, { verifier, state, redirect_uri: REDIRECT_URI, created: Date.now() });
  let resolveCb; const cb = new Promise((res) => { resolveCb = res; });
  const srv = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://127.0.0.1:4153');
    if (u.pathname !== '/oauth2callback') { res.writeHead(404); res.end('not found'); return; }
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end('<html><body style="font-family:system-ui;padding:2.5rem"><h2>Otorisasi selesai ✓</h2><p>Silakan tutup tab ini dan kembali ke terminal.</p></body></html>');
    resolveCb({ code: u.searchParams.get('code'), state: u.searchParams.get('state'), error: u.searchParams.get('error') });
  });
  await new Promise((res, rej) => { srv.once('error', (e) => rej(new Error('Tidak bisa membuka 127.0.0.1:4153 — port terpakai? ' + e.message))); srv.listen(4153, '127.0.0.1', res); });
  const u = new URL('https://accounts.google.com/o/oauth2/v2/auth');
  for (const [k, v] of Object.entries({ client_id: c.id, redirect_uri: REDIRECT_URI, response_type: 'code', scope: SCOPES.join(' '), access_type: 'offline', prompt: 'consent', state, code_challenge: challenge, code_challenge_method: 'S256' })) u.searchParams.set(k, v);
  console.log('\nBuka URL ini di browser (HP/komputer yang bisa menjangkau 127.0.0.1:4153 di mesin ini):\n');
  console.log(u.toString() + '\n');
  console.log('Menunggu callback di ' + REDIRECT_URI + ' ... (Ctrl-C untuk batal)');
  const timer = setTimeout(() => { console.error('Waktu habis (10 menit). Ulangi auth-login.'); srv.close(); process.exit(1); }, 600000);
  const r = await cb; clearTimeout(timer); srv.close();
  if (r.error) die('Google menolak otorisasi: ' + r.error);
  if (r.state !== state) die('State tidak cocok.');
  await exchangeCode(r.code || '');
  await cmdWhoami();
}

async function cmdWhoami() {
  const at = await accessToken();
  const r = await api('https://www.googleapis.com/youtube/v3/channels?part=snippet,contentDetails&mine=true', { headers: { Authorization: 'Bearer ' + at } });
  if (!r.ok) die('channels.list gagal: HTTP ' + r.status + ' ' + (r.text || '').slice(0, 300));
  const ch = r.json.items && r.json.items[0];
  if (!ch) die('Akun ini belum punya channel YouTube.');
  console.log('Channel : ' + ch.snippet.title + '\nID      : ' + ch.id);
}

/* ---------- resumable upload ---------- */
async function initSession(at, size, meta, mime) {
  const r = await api('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=true', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + at, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Length': String(size), 'X-Upload-Content-Type': mime },
    body: JSON.stringify(meta),
  });
  if (r.netErr || !r.ok) die('Inisialisasi upload gagal: ' + (r.text || '').slice(0, 500));
  const loc = r.headers.get('location'); if (!loc) die('Tidak ada header Location.');
  return loc;
}
async function queryStatus(loc, at, size) {
  try {
    const r = await fetch(loc, { method: 'PUT', headers: { Authorization: 'Bearer ' + at, 'Content-Length': '0', 'Content-Range': `bytes */${size}` } });
    if (r.status === 308) { const rng = r.headers.get('range'); return { offset: rng ? parseInt(rng.split('-')[1], 10) + 1 : 0, status: 308 }; }
    if (r.status === 200 || r.status === 201) return { done: true, json: await r.json() };
    return { err: r.status };
  } catch (e) { return { net: true }; }
}
async function uploadVideo(at, file, meta, mime = 'video/mp4') {
  const size = (await stat(file)).size;
  console.log(`Upload ${(size / 1048576).toFixed(1)} MB (chunk 1 MB, resume otomatis)...`);
  let loc = await initSession(at, size, meta, mime);
  const fh = await open(file, 'r');
  let offset = 0, result = null, fail = 0, n = 0; const t0 = Date.now(); let lastLog = 0;
  while (offset < size) {
    const len = Math.min(CHUNK, size - offset); const buf = Buffer.alloc(len);
    await fh.read(buf, 0, len, offset);
    const r = await api(loc, { method: 'PUT', headers: { Authorization: 'Bearer ' + at, 'Content-Type': mime, 'Content-Length': String(len), 'Content-Range': `bytes ${offset}-${offset + len - 1}/${size}` }, body: buf });
    if (r.netErr) {
      fail++; if (fail % 5 === 0) console.log(`  jaringan putus (${r.text}) @ ${(offset / 1048576).toFixed(0)} MB — cek posisi sesi...`);
      await sleep(Math.min(8000, 700 * fail));
      const q = await queryStatus(loc, at, size);
      if (q.done) { result = q.json; break; }
      if (q.offset != null) { if (q.offset !== offset) { offset = q.offset; fail = 0; } continue; }
      if (!q.err && !q.offset && fail > 12) { console.log('  sesi upload macet — mulai sesi baru...'); loc = await initSession(at, size, meta, mime); offset = 0; fail = 0; }
      if (fail > 80) die('Upload gagal: jaringan terus terputus.');
      continue;
    }
    if (r.status === 200 || r.status === 201) { result = r.json; break; }
    if (r.status === 308) {
      const rng = r.headers.get('range'); const next = rng ? parseInt(rng.split('-')[1], 10) + 1 : offset + len;
      if (next <= offset) { fail++; await sleep(1000); if (fail > 20) die('Upload macet: offset tidak maju.'); } else { offset = next; fail = 0; }
      const now = Date.now();
      if (now - lastLog > 15000 || offset >= size) { lastLog = now; const s = Math.max((now - t0) / 1000, 1); console.log(`  ${(offset / size * 100).toFixed(1)}% (${(offset / 1048576).toFixed(0)}/${(size / 1048576).toFixed(0)} MB, ${(offset / 1048576 / s).toFixed(2)} MB/s)`); }
      continue;
    }
    if ([404, 410].includes(r.status)) { fail++; if (fail > 3) { loc = await initSession(at, size, meta, mime); offset = 0; fail = 0; } continue; }
    if (r.status >= 500) { fail++; await sleep(1500 * Math.min(fail, 6)); const q = await queryStatus(loc, at, size); if (q.done) { result = q.json; break; } if (q.offset != null) { offset = q.offset; continue; } if (fail > 25) die('Server error berulang: ' + (r.text || '').slice(0, 300)); continue; }
    die('Upload gagal: HTTP ' + r.status + ' ' + (r.text || '').slice(0, 600));
  }
  await fh.close();
  return result;
}

async function setStatus(at, id, status) {
  // Semua field boolean dikirim eksplisit: update parsial bisa mereset embeddable/publicStatsViewable ke false.
  const body = { id, status: { license: 'youtube', embeddable: true, publicStatsViewable: true, selfDeclaredMadeForKids: false, ...status } };
  return api('https://www.googleapis.com/youtube/v3/videos?part=status', { method: 'PUT', headers: { Authorization: 'Bearer ' + at, 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
}
async function getStatus(at, id) {
  const r = await api(`https://www.googleapis.com/youtube/v3/videos?part=status,processingDetails,contentDetails,snippet&id=${id}`, { headers: { Authorization: 'Bearer ' + at } });
  return r.json && r.json.items && r.json.items[0];
}

async function cmdUpload() {
  const manifestPath = path.resolve(args[1] || 'upload.json');
  if (!existsSync(manifestPath)) die('Manifest tidak ditemukan: ' + manifestPath);
  const dir = path.dirname(manifestPath);
  const m = JSON.parse(await readFile(manifestPath, 'utf8'));
  const rel = p => path.isAbsolute(p) ? p : path.join(dir, p);
  const flagVal = (name) => { const i = args.indexOf('--' + name); return i >= 0 ? (args[i + 1] && !args[i + 1].startsWith('--') ? args[i + 1] : true) : null; };
  const privacy = flagVal('privacy') || m.privacy || 'private';
  const publish = args.includes('--publish') || m.publish === true;
  if (!['private', 'unlisted', 'public'].includes(privacy)) die('privacy harus private|unlisted|public');
  const resultFile = manifestPath.replace(/\.json$/i, '') + '.result.json';
  if (existsSync(resultFile) && !args.includes('--force')) {
    const prev = JSON.parse(await readFile(resultFile, 'utf8'));
    console.log(`Sudah pernah diupload: https://youtu.be/${prev.id} (pakai --force untuk upload ulang)`);
    if (publish && prev.privacy !== 'public') await cmdSetPrivacy([prev.id, 'public']);
    return;
  }
  const videoFile = rel(m.video);
  if (!existsSync(videoFile)) die('Video tidak ditemukan: ' + videoFile);
  const description = m.descriptionFile ? await readFile(rel(m.descriptionFile), 'utf8') : (m.description || '');
  const meta = {
    snippet: { title: m.title, description, tags: m.tags || [], categoryId: String(m.categoryId || '10'), defaultLanguage: m.language || 'id', defaultAudioLanguage: m.audioLanguage || m.language || 'id' },
    status: { privacyStatus: privacy, selfDeclaredMadeForKids: !!m.madeForKids, containsSyntheticMedia: m.containsSyntheticMedia !== false, embeddable: true, publicStatsViewable: true, license: 'youtube' },
  };
  const at = await accessToken();
  const res = await uploadVideo(at, videoFile, meta, m.mime || 'video/mp4');
  if (!res || !res.id) die('Upload tidak mengembalikan video id.');
  const out = { id: res.id, title: res.snippet && res.snippet.title, privacyReturned: res.status && res.status.privacyStatus, requestedPrivacy: privacy, uploaded: new Date().toISOString(), url: 'https://youtu.be/' + res.id, studio: 'https://studio.youtube.com/video/' + res.id + '/edit', thumbnail: null, captions: [] };
  console.log(`Video terupload: ${out.url}  (status dari API: ${out.privacyReturned})`);
  // thumbnail
  if (m.thumbnail) {
    const tf = rel(m.thumbnail);
    if (existsSync(tf)) {
      const img = await readFile(tf);
      const r = await api(`https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId=${res.id}`, { method: 'POST', headers: { Authorization: 'Bearer ' + at, 'Content-Type': m.thumbnailMime || 'image/jpeg', 'Content-Length': String(img.length) }, body: img });
      if (r.ok) { out.thumbnail = 'ok'; console.log('Thumbnail terpasang.'); }
      else console.warn('Thumbnail GAGAL (channel mungkin belum verifikasi nomor HP): HTTP ' + r.status + ' ' + (r.text || '').slice(0, 200));
    } else console.warn('Thumbnail tidak ditemukan: ' + tf);
  }
  // captions
  const caps = m.captions || (m.captionsFile ? [{ file: m.captionsFile, language: m.language || 'id', name: m.captionsName || 'Bahasa Indonesia' }] : []);
  for (const cp of caps) {
    const cf = rel(cp.file);
    if (!existsSync(cf)) { console.warn('Caption tidak ditemukan: ' + cf); continue; }
    const data = await readFile(cf); const boundary = '----yt' + crypto.randomBytes(8).toString('hex');
    const metaJson = JSON.stringify({ snippet: { videoId: res.id, language: cp.language || 'id', name: cp.name || cp.language || 'Bahasa Indonesia', isDraft: false } });
    const body = Buffer.concat([Buffer.from(`--${boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n${metaJson}\r\n--${boundary}\r\nContent-Type: application/octet-stream\r\n\r\n`), data, Buffer.from(`\r\n--${boundary}--\r\n`)]);
    const r = await api('https://www.googleapis.com/upload/youtube/v3/captions?uploadType=multipart&part=snippet', { method: 'POST', headers: { Authorization: 'Bearer ' + at, 'Content-Type': 'multipart/related; boundary=' + boundary, 'Content-Length': String(body.length) }, body });
    if (r.ok) { out.captions.push({ language: cp.language || 'id', status: 'ok' }); console.log('Subtitle ' + (cp.language || 'id') + ' terpasang.'); }
    else console.warn('Subtitle GAGAL: HTTP ' + r.status + ' ' + (r.text || '').slice(0, 200));
  }
  // playlist
  if (m.playlistId) {
    const r = await api('https://www.googleapis.com/youtube/v3/playlistItems?part=snippet', { method: 'POST', headers: { Authorization: 'Bearer ' + at, 'Content-Type': 'application/json' }, body: JSON.stringify({ snippet: { playlistId: m.playlistId, resourceId: { kind: 'youtube#video', videoId: res.id } } }) });
    if (r.ok) console.log('Masuk playlist ' + m.playlistId); else console.warn('Gagal masuk playlist: HTTP ' + r.status);
  }
  await writeFile(resultFile, JSON.stringify(out, null, 1));
  if (publish || privacy !== 'public') {
    if (publish) await cmdSetPrivacy([res.id, 'public', resultFile]);
    else console.log('Status masih ' + privacy + '. Untuk publish: node yt-upload.mjs set-privacy ' + res.id + ' public');
  }
  console.log('Studio: ' + out.studio);
  if (m.containsSyntheticMedia !== false) console.log('Catatan: flag containsSyntheticMedia sudah dikirim; YouTube tidak selalu menampilkannya saat dibaca balik → cek centang "Altered or synthetic content" di Studio.');
}

async function cmdSetPrivacy(rest) {
  const id = rest[0] || args[1]; const priv = rest[1] || args[2];
  if (!id || !['public', 'private', 'unlisted'].includes(priv)) die('usage: set-privacy <videoId> public|private|unlisted');
  const at = await accessToken();
  const r = await setStatus(at, id, { privacyStatus: priv, containsSyntheticMedia: true });
  if (r.netErr || !r.ok) die('Update gagal: ' + (r.text || '').slice(0, 400));
  await sleep(4000);
  const v = await getStatus(at, id);
  const actual = v && v.status && v.status.privacyStatus;
  console.log(`Diminta: ${priv} | Terbaca dari API: ${actual}`);
  if (priv === 'public' && actual !== 'public') {
    console.log('YouTube memaksa video tetap ' + actual + '. Ini biasa untuk project Cloud yang belum lolos audit API (dibuat setelah 28 Juli 2020).');
    console.log('Solusi: buka https://studio.youtube.com/video/' + id + '/edit → ubah visibilitas ke Public manual (1 klik), atau ajukan audit API.');
  }
}

async function cmdStatus() {
  const id = args[1]; if (!id) die('usage: status <videoId>');
  const at = await accessToken(); const v = await getStatus(at, id);
  if (!v) die('Video tidak ditemukan: ' + id);
  console.log(JSON.stringify({ id: v.id, title: v.snippet.title, privacy: v.status.privacyStatus, upload: v.status.uploadStatus, processing: v.processingDetails && v.processingDetails.processingStatus, synthetic: v.status.containsSyntheticMedia, madeForKids: v.status.madeForKids, embeddable: v.status.embeddable, category: v.snippet.categoryId, lang: v.snippet.defaultLanguage, tags: (v.snippet.tags || []).length, descLen: (v.snippet.description || '').length, duration: v.contentDetails.duration, definition: v.contentDetails.definition, caption: v.contentDetails.caption, customThumb: v.contentDetails.hasCustomThumbnail }, null, 1));
}

try {
  if (cmd === 'auth-url') await cmdAuthUrl();
  else if (cmd === 'auth-login') await cmdAuthLogin();
  else if (cmd === 'auth-exchange') await cmdAuthExchange();
  else if (cmd === 'whoami') await cmdWhoami();
  else if (cmd === 'upload') await cmdUpload();
  else if (cmd === 'set-privacy') await cmdSetPrivacy(args.slice(1));
  else if (cmd === 'status') await cmdStatus();
  else console.log('usage: node yt-upload.mjs auth-login | auth-url | auth-exchange (kode via stdin tersembunyi) | whoami | upload <manifest.json> [--privacy private|unlisted|public] [--publish] [--force] | set-privacy <videoId> public|private|unlisted | status <videoId>');
} catch (e) { die(e && e.stack ? e.message : String(e)); }
