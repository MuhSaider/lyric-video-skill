#!/usr/bin/env node
// yt-upload.mjs — generic YouTube uploader (OAuth 2.0 + YouTube Data API v3), resilient on flaky connections.
//
// One-time per Google account (run it YOURSELF in your terminal — OAuth codes must never go through chat or CLI args):
//   node yt-upload.mjs auth-login            (recommended: local server 127.0.0.1:4153 captures the redirect & exchanges the code automatically)
//   node yt-upload.mjs auth-url              (print the consent URL only)
//   node yt-upload.mjs auth-exchange         (read the redirect URL/code from a hidden stdin prompt, then exchange it for a token)
//
// Per video (JSON manifest, see upload.example.json):
//   node yt-upload.mjs upload upload.json [--privacy private|unlisted|public] [--publish] [--force]
//   node yt-upload.mjs whoami
//   node yt-upload.mjs status <videoId>
//   node yt-upload.mjs set-privacy <videoId> public|private|unlisted
//
// Credentials are stored in ~/.config/yt-upload/ (override with env YT_UPLOAD_HOME), mode 600.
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
const CHUNK = 1024 * 1024; // 1 MiB (multiple of 256 KiB)

const args = process.argv.slice(2);
const cmd = args[0];
function die(msg) { console.error('ERROR: ' + msg); process.exit(1); }
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
async function ensureHome() { await mkdir(HOME, { recursive: true, mode: 0o700 }); }
async function saveJson(file, obj, mode = 0o600) { await ensureHome(); await writeFile(file, JSON.stringify(obj, null, 1), { mode }); }

async function loadClient() {
  if (!existsSync(CLIENT_FILE)) die(`OAuth client file not found at ${CLIENT_FILE}.\nRun the wizard: bash setup-youtube-auth.sh  (or put an OAuth Desktop app JSON there).`);
  const j = JSON.parse(await readFile(CLIENT_FILE, 'utf8'));
  const c = j.installed || j.web || j;
  if (!c.client_id || !c.client_secret) die('oauth-client.json does not contain client_id/client_secret.');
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
  if (!existsSync(TOKEN_FILE)) die('No token yet. Run: node yt-upload.mjs auth-login  (or auth-url then auth-exchange).');
  const tok = JSON.parse(await readFile(TOKEN_FILE, 'utf8'));
  if (tok.access_token && tok.expiry && Date.now() < tok.expiry - 60000) return tok.access_token;
  if (!tok.refresh_token) die('Token has no refresh_token. Repeat auth-login / auth-url → auth-exchange (prompt=consent).');
  const c = await loadClient();
  const r = await api('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ client_id: c.id, client_secret: c.secret, refresh_token: tok.refresh_token, grant_type: 'refresh_token' }) });
  if (r.netErr || !r.ok) die('Token refresh failed: ' + (r.text || 'network').slice(0, 300));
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
  if (!stdin.isTTY) { // pipe / non-interactive: read all of stdin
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
    if (u.searchParams.get('error')) die('Google denied authorisation: ' + u.searchParams.get('error'));
  }
  if (!code) die('No authorisation code found in the input.');
  const st = JSON.parse(await readFile(STATE_FILE, 'utf8'));
  if (gotState && st.state && gotState !== st.state) die('State mismatch — repeat auth-url / auth-login.');
  const c = await loadClient();
  const r = await api('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ code, client_id: c.id, client_secret: c.secret, redirect_uri: st.redirect_uri || REDIRECT_URI, grant_type: 'authorization_code', code_verifier: st.verifier }) });
  if (r.netErr || !r.ok) die('Code exchange failed: ' + (r.text || '').slice(0, 400));
  if (!r.json.refresh_token) console.error('WARNING: no refresh_token in the response — repeat auth-login/auth-url if refresh fails later.');
  await saveJson(TOKEN_FILE, { refresh_token: r.json.refresh_token, access_token: r.json.access_token, expiry: Date.now() + (r.json.expires_in || 3600) * 1000, scope: r.json.scope, obtained: new Date().toISOString() });
  console.log('Token saved to ' + TOKEN_FILE + ' (mode 600).');
}

async function cmdAuthExchange() {
  // The code/URL is NOT accepted as a CLI argument (keeps it out of shell history) and must NEVER come from chat.
  const input = await readHidden('Paste the redirect URL / authorisation code (hidden): ');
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
    res.end('<html><body style="font-family:system-ui;padding:2.5rem"><h2>Authorisation complete ✓</h2><p>You can close this tab and return to the terminal.</p></body></html>');
    resolveCb({ code: u.searchParams.get('code'), state: u.searchParams.get('state'), error: u.searchParams.get('error') });
  });
  await new Promise((res, rej) => { srv.once('error', (e) => rej(new Error('Cannot bind 127.0.0.1:4153 — port in use? ' + e.message))); srv.listen(4153, '127.0.0.1', res); });
  const u = new URL('https://accounts.google.com/o/oauth2/v2/auth');
  for (const [k, v] of Object.entries({ client_id: c.id, redirect_uri: REDIRECT_URI, response_type: 'code', scope: SCOPES.join(' '), access_type: 'offline', prompt: 'consent', state, code_challenge: challenge, code_challenge_method: 'S256' })) u.searchParams.set(k, v);
  console.log('\nOpen this URL in a browser (a phone/computer that can reach 127.0.0.1:4153 on this machine):\n');
  console.log(u.toString() + '\n');
  console.log('Waiting for the callback at ' + REDIRECT_URI + ' ... (Ctrl-C to cancel)');
  const timer = setTimeout(() => { console.error('Timed out (10 minutes). Repeat auth-login.'); srv.close(); process.exit(1); }, 600000);
  const r = await cb; clearTimeout(timer); srv.close();
  if (r.error) die('Google denied authorisation: ' + r.error);
  if (r.state !== state) die('State mismatch.');
  await exchangeCode(r.code || '');
  await cmdWhoami();
}

async function cmdWhoami() {
  const at = await accessToken();
  const r = await api('https://www.googleapis.com/youtube/v3/channels?part=snippet,contentDetails&mine=true', { headers: { Authorization: 'Bearer ' + at } });
  if (!r.ok) die('channels.list failed: HTTP ' + r.status + ' ' + (r.text || '').slice(0, 300));
  const ch = r.json.items && r.json.items[0];
  if (!ch) die('This Google account has no YouTube channel yet.');
  console.log('Channel : ' + ch.snippet.title + '\nID      : ' + ch.id);
}

/* ---------- resumable upload ---------- */
async function initSession(at, size, meta, mime) {
  const r = await api('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=true', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + at, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Length': String(size), 'X-Upload-Content-Type': mime },
    body: JSON.stringify(meta),
  });
  if (r.netErr || !r.ok) die('Upload initialisation failed: ' + (r.text || '').slice(0, 500));
  const loc = r.headers.get('location'); if (!loc) die('No Location header returned.');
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
  console.log(`Uploading ${(size / 1048576).toFixed(1)} MB (1 MB chunks, automatic resume)...`);
  let loc = await initSession(at, size, meta, mime);
  const fh = await open(file, 'r');
  let offset = 0, result = null, fail = 0; const t0 = Date.now(); let lastLog = 0;
  while (offset < size) {
    const len = Math.min(CHUNK, size - offset); const buf = Buffer.alloc(len);
    await fh.read(buf, 0, len, offset);
    const r = await api(loc, { method: 'PUT', headers: { Authorization: 'Bearer ' + at, 'Content-Type': mime, 'Content-Length': String(len), 'Content-Range': `bytes ${offset}-${offset + len - 1}/${size}` }, body: buf });
    if (r.netErr) {
      fail++; if (fail % 5 === 0) console.log(`  connection dropped (${r.text}) @ ${(offset / 1048576).toFixed(0)} MB — checking session offset...`);
      await sleep(Math.min(8000, 700 * fail));
      const q = await queryStatus(loc, at, size);
      if (q.done) { result = q.json; break; }
      if (q.offset != null) { if (q.offset !== offset) { offset = q.offset; fail = 0; } continue; }
      if (!q.err && !q.offset && fail > 12) { console.log('  upload session stuck — starting a new session...'); loc = await initSession(at, size, meta, mime); offset = 0; fail = 0; }
      if (fail > 80) die('Upload failed: the network keeps dropping.');
      continue;
    }
    if (r.status === 200 || r.status === 201) { result = r.json; break; }
    if (r.status === 308) {
      const rng = r.headers.get('range'); const next = rng ? parseInt(rng.split('-')[1], 10) + 1 : offset + len;
      if (next <= offset) { fail++; await sleep(1000); if (fail > 20) die('Upload stuck: offset not advancing.'); } else { offset = next; fail = 0; }
      const now = Date.now();
      if (now - lastLog > 15000 || offset >= size) { lastLog = now; const s = Math.max((now - t0) / 1000, 1); console.log(`  ${(offset / size * 100).toFixed(1)}% (${(offset / 1048576).toFixed(0)}/${(size / 1048576).toFixed(0)} MB, ${(offset / 1048576 / s).toFixed(2)} MB/s)`); }
      continue;
    }
    if ([404, 410].includes(r.status)) { fail++; if (fail > 3) { loc = await initSession(at, size, meta, mime); offset = 0; fail = 0; } continue; }
    if (r.status >= 500) { fail++; await sleep(1500 * Math.min(fail, 6)); const q = await queryStatus(loc, at, size); if (q.done) { result = q.json; break; } if (q.offset != null) { offset = q.offset; continue; } if (fail > 25) die('Repeated server errors: ' + (r.text || '').slice(0, 300)); continue; }
    die('Upload failed: HTTP ' + r.status + ' ' + (r.text || '').slice(0, 600));
  }
  await fh.close();
  return result;
}

async function setStatus(at, id, status) {
  // Always send every boolean explicitly: a partial update resets embeddable/publicStatsViewable to false.
  const body = { id, status: { license: 'youtube', embeddable: true, publicStatsViewable: true, selfDeclaredMadeForKids: false, ...status } };
  return api('https://www.googleapis.com/youtube/v3/videos?part=status', { method: 'PUT', headers: { Authorization: 'Bearer ' + at, 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
}
async function getStatus(at, id) {
  const r = await api(`https://www.googleapis.com/youtube/v3/videos?part=status,processingDetails,contentDetails,snippet&id=${id}`, { headers: { Authorization: 'Bearer ' + at } });
  return r.json && r.json.items && r.json.items[0];
}

async function cmdUpload() {
  const manifestPath = path.resolve(args[1] || 'upload.json');
  if (!existsSync(manifestPath)) die('Manifest not found: ' + manifestPath);
  const dir = path.dirname(manifestPath);
  const m = JSON.parse(await readFile(manifestPath, 'utf8'));
  const rel = p => path.isAbsolute(p) ? p : path.join(dir, p);
  const flagVal = (name) => { const i = args.indexOf('--' + name); return i >= 0 ? (args[i + 1] && !args[i + 1].startsWith('--') ? args[i + 1] : true) : null; };
  const privacy = flagVal('privacy') || m.privacy || 'private';
  const publish = args.includes('--publish') || m.publish === true;
  if (!['private', 'unlisted', 'public'].includes(privacy)) die('privacy must be private|unlisted|public');
  const resultFile = manifestPath.replace(/\.json$/i, '') + '.result.json';
  if (existsSync(resultFile) && !args.includes('--force')) {
    const prev = JSON.parse(await readFile(resultFile, 'utf8'));
    console.log(`Already uploaded: https://youtu.be/${prev.id} (use --force to upload again)`);
    if (publish && prev.privacy !== 'public') await cmdSetPrivacy([prev.id, 'public']);
    return;
  }
  const videoFile = rel(m.video);
  if (!existsSync(videoFile)) die('Video not found: ' + videoFile);
  const description = m.descriptionFile ? await readFile(rel(m.descriptionFile), 'utf8') : (m.description || '');
  const meta = {
    snippet: { title: m.title, description, tags: m.tags || [], categoryId: String(m.categoryId || '10'), defaultLanguage: m.language || 'en', defaultAudioLanguage: m.audioLanguage || m.language || 'en' },
    status: { privacyStatus: privacy, selfDeclaredMadeForKids: !!m.madeForKids, containsSyntheticMedia: m.containsSyntheticMedia !== false, embeddable: true, publicStatsViewable: true, license: 'youtube' },
  };
  const at = await accessToken();
  const res = await uploadVideo(at, videoFile, meta, m.mime || 'video/mp4');
  if (!res || !res.id) die('Upload did not return a video id.');
  const out = { id: res.id, title: res.snippet && res.snippet.title, privacyReturned: res.status && res.status.privacyStatus, requestedPrivacy: privacy, uploaded: new Date().toISOString(), url: 'https://youtu.be/' + res.id, studio: 'https://studio.youtube.com/video/' + res.id + '/edit', thumbnail: null, captions: [] };
  console.log(`Video uploaded: ${out.url}  (API status: ${out.privacyReturned})`);
  // thumbnail
  if (m.thumbnail) {
    const tf = rel(m.thumbnail);
    if (existsSync(tf)) {
      const img = await readFile(tf);
      const r = await api(`https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId=${res.id}`, { method: 'POST', headers: { Authorization: 'Bearer ' + at, 'Content-Type': m.thumbnailMime || 'image/jpeg', 'Content-Length': String(img.length) }, body: img });
      if (r.ok) { out.thumbnail = 'ok'; console.log('Custom thumbnail set.'); }
      else console.warn('Thumbnail FAILED (channel may not have verified its phone number yet): HTTP ' + r.status + ' ' + (r.text || '').slice(0, 200));
    } else console.warn('Thumbnail not found: ' + tf);
  }
  // captions
  const caps = m.captions || (m.captionsFile ? [{ file: m.captionsFile, language: m.language || 'en', name: m.captionsName || 'English' }] : []);
  for (const cp of caps) {
    const cf = rel(cp.file);
    if (!existsSync(cf)) { console.warn('Caption file not found: ' + cf); continue; }
    const data = await readFile(cf); const boundary = '----yt' + crypto.randomBytes(8).toString('hex');
    const metaJson = JSON.stringify({ snippet: { videoId: res.id, language: cp.language || 'en', name: cp.name || cp.language || 'English', isDraft: false } });
    const body = Buffer.concat([Buffer.from(`--${boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n${metaJson}\r\n--${boundary}\r\nContent-Type: application/octet-stream\r\n\r\n`), data, Buffer.from(`\r\n--${boundary}--\r\n`)]);
    const r = await api('https://www.googleapis.com/upload/youtube/v3/captions?uploadType=multipart&part=snippet', { method: 'POST', headers: { Authorization: 'Bearer ' + at, 'Content-Type': 'multipart/related; boundary=' + boundary, 'Content-Length': String(body.length) }, body });
    if (r.ok) { out.captions.push({ language: cp.language || 'en', status: 'ok' }); console.log('Caption track ' + (cp.language || 'en') + ' uploaded.'); }
    else console.warn('Caption upload FAILED: HTTP ' + r.status + ' ' + (r.text || '').slice(0, 200));
  }
  // playlist
  if (m.playlistId) {
    const r = await api('https://www.googleapis.com/youtube/v3/playlistItems?part=snippet', { method: 'POST', headers: { Authorization: 'Bearer ' + at, 'Content-Type': 'application/json' }, body: JSON.stringify({ snippet: { playlistId: m.playlistId, resourceId: { kind: 'youtube#video', videoId: res.id } } }) });
    if (r.ok) console.log('Added to playlist ' + m.playlistId); else console.warn('Failed to add to playlist: HTTP ' + r.status);
  }
  await writeFile(resultFile, JSON.stringify(out, null, 1));
  if (publish || privacy !== 'public') {
    if (publish) await cmdSetPrivacy([res.id, 'public', resultFile]);
    else console.log('Status is still ' + privacy + '. To publish: node yt-upload.mjs set-privacy ' + res.id + ' public');
  }
  console.log('Studio: ' + out.studio);
  if (m.containsSyntheticMedia !== false) console.log('Note: the containsSyntheticMedia flag was sent; YouTube does not always return it on read-back → confirm the "Altered or synthetic content" checkbox in Studio.');
}

async function cmdSetPrivacy(rest) {
  const id = rest[0] || args[1]; const priv = rest[1] || args[2];
  if (!id || !['public', 'private', 'unlisted'].includes(priv)) die('usage: set-privacy <videoId> public|private|unlisted');
  const at = await accessToken();
  const r = await setStatus(at, id, { privacyStatus: priv, containsSyntheticMedia: true });
  if (r.netErr || !r.ok) die('Update failed: ' + (r.text || '').slice(0, 400));
  await sleep(4000);
  const v = await getStatus(at, id);
  const actual = v && v.status && v.status.privacyStatus;
  console.log(`Requested: ${priv} | Read back from API: ${actual}`);
  if (priv === 'public' && actual !== 'public') {
    console.log('YouTube is keeping the video ' + actual + '. This is normal for Cloud projects that have not passed the API audit (created after 28 July 2020).');
    console.log('Fix: open https://studio.youtube.com/video/' + id + '/edit → change visibility to Public manually (one click), or apply for the API audit.');
  }
}

async function cmdStatus() {
  const id = args[1]; if (!id) die('usage: status <videoId>');
  const at = await accessToken(); const v = await getStatus(at, id);
  if (!v) die('Video not found: ' + id);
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
  else console.log('usage: node yt-upload.mjs auth-login | auth-url | auth-exchange (code via hidden stdin) | whoami | upload <manifest.json> [--privacy private|unlisted|public] [--publish] [--force] | set-privacy <videoId> public|private|unlisted | status <videoId>');
} catch (e) { die(e && e.stack ? e.message : String(e)); }
