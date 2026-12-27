// Frame-exact renderer: Chromium (headless shell) -> CDP screenshots -> ffmpeg pipe.
// usage: node build/render.mjs --from 0 --to 20 --out out/preview.mp4 --w 1280 --h 720 --fps 30 --fmt jpeg --q 95 --crf 16 --preset medium
import { chromium } from 'playwright-core';
import { findBrowser, requireBrowser } from './browser.mjs';
import { spawn } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { once } from 'node:events';
import { mkdirSync } from 'node:fs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, '..');
const opt = { from: '0', to: '196.3', out: 'out/video.mp4', w: '1920', h: '1080', fps: '30', fmt: 'jpeg', q: '95', crf: '16', preset: 'medium', audio: 'assets/audio.m4a', x264: 'high', log: '30' };
const a = process.argv.slice(2);
for (let i = 0; i < a.length; i += 2) opt[a[i].replace(/^--/, '')] = a[i + 1];
const EXE = requireBrowser(opt.browser || 'shell');
const FPS = +opt.fps, FROM = +opt.from, TO = +opt.to, W = +opt.w, H = +opt.h;
const nStart = Math.round(FROM * FPS), nEnd = Math.round(TO * FPS), total = nEnd - nStart;

const ffArgs = ['-hide_banner', '-loglevel', 'error', '-y',
  '-f', 'image2pipe', '-vcodec', opt.fmt === 'png' ? 'png' : 'mjpeg', '-framerate', String(FPS), '-i', '-'];
if (opt.audio !== 'none') ffArgs.push('-ss', String(FROM), '-t', String(TO - FROM), '-i', path.join(root, opt.audio));
ffArgs.push('-map', '0:v:0');
if (opt.audio !== 'none') ffArgs.push('-map', '1:a:0');
ffArgs.push('-c:v', 'libx264', '-preset', opt.preset, '-crf', String(opt.crf), '-pix_fmt', 'yuv420p',
  '-profile:v', opt.x264, '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv',
  '-vf', 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
  '-r', String(FPS), '-g', String(FPS * 2), '-movflags', '+faststart');
if (opt.audio !== 'none') ffArgs.push('-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-ac', '2');
ffArgs.push('-t', String(total / FPS), path.resolve(root, opt.out));
mkdirSync(path.dirname(path.resolve(root, opt.out)), { recursive: true });

const browser = await chromium.launch({ executablePath: EXE, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--allow-file-access-from-files', '--hide-scrollbars', '--force-color-profile=srgb', '--font-render-hinting=none'] });
const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
const page = await ctx.newPage();
page.on('pageerror', e => console.log('[pageerror]', e.message));
await page.goto('file://' + path.join(root, 'index.html') + '?clean=1', { waitUntil: 'load' });
await page.waitForFunction('window.OPENER && window.OPENER.ready', null, { timeout: 120000 });
const cdp = await ctx.newCDPSession(page);

const ff = spawn('/usr/bin/ffmpeg', ffArgs, { stdio: ['pipe', 'inherit', 'pipe'] });
ff.stderr.on('data', d => process.stderr.write('[ffmpeg] ' + d));
const ffDone = new Promise((res, rej) => { ff.on('close', code => code === 0 ? res() : rej(new Error('ffmpeg exit ' + code))); });

async function grab(t) {
  await page.evaluate(tt => { window.OPENER.seek(tt); }, t);
  const shot = await cdp.send('Page.captureScreenshot', opt.fmt === 'png'
    ? { format: 'png', fromSurface: true }
    : { format: 'jpeg', quality: +opt.q, fromSurface: true });
  return Buffer.from(shot.data, 'base64');
}
// warm-up (fonts/images already ready, first paint)
await page.evaluate(() => window.OPENER.seek(0));
await grab(0);
const t0 = Date.now(); let bytes = 0;
for (let i = 0; i < total; i++) {
  const n = nStart + i, t = n / FPS;
  const buf = await grab(t);
  bytes += buf.length;
  if (!ff.stdin.write(buf)) await once(ff.stdin, 'drain');
  if (i % (+opt.log * FPS) === 0 || i === total - 1) {
    const el = (Date.now() - t0) / 1000, rate = (i + 1) / el, eta = (total - i - 1) / rate;
    console.log(`[${((i + 1) / total * 100).toFixed(1)}%] frame ${i + 1}/${total} t=${t.toFixed(2)}s ${rate.toFixed(2)} fps eta ${(eta / 60).toFixed(1)} min`);
  }
}
ff.stdin.end();
await ffDone;
await browser.close();
console.log(`done ${opt.out} frames=${total} secs=${((Date.now() - t0) / 1000).toFixed(0)} avgKB=${Math.round(bytes / total / 1024)}`);
