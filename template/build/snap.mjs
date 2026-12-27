// Snap key frames of the lyric video for visual review.
// usage: node build/snap.mjs --times 1,8.5,9.4 --out /tmp/opencode/lagu/snaps --dsf 0.5 --prefix a
import { chromium } from 'playwright-core';
import { findBrowser, requireBrowser } from './browser.mjs';
import { mkdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const opt = { times: '', out: '/tmp/opencode/lagu/snaps', dsf: '0.5', prefix: 's', page: 'index.html', w: '1920', h: '1080' };
for (let i = 0; i < args.length; i += 2) { const k = args[i].replace(/^--/, ''); opt[k] = args[i + 1]; }
const EXE = requireBrowser('chrome');
await mkdir(opt.out, { recursive: true });
const browser = await chromium.launch({ executablePath: EXE, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--allow-file-access-from-files', '--hide-scrollbars', '--force-color-profile=srgb'] });
const ctx = await browser.newContext({ viewport: { width: +opt.w, height: +opt.h }, deviceScaleFactor: +opt.dsf });
const page = await ctx.newPage();
page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.log('[console]', m.type(), m.text()); });
page.on('pageerror', e => console.log('[pageerror]', e.message));
const url = 'file://' + path.join(root, opt.page) + '?clean=1';
await page.goto(url, { waitUntil: 'load' });
await page.waitForFunction('window.OPENER && window.OPENER.ready', null, { timeout: 60000 });
const times = opt.times.split(',').map(Number);
const cdp = await ctx.newCDPSession(page);
const { writeFile } = await import('node:fs/promises');
await page.evaluate(() => { window.OPENER.seek(0); });
await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 80 });
for (const t of times) {
  const t0 = Date.now();
  await page.evaluate((tt) => { window.OPENER.seek(tt); }, t);
  const name = `${opt.prefix}_${t.toFixed(2).padStart(6, '0')}.jpg`;
  const shot = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: +opt.q || 88, fromSurface: true });
  await writeFile(path.join(opt.out, name), Buffer.from(shot.data, 'base64'));
  console.log('snap', name, (Date.now() - t0) + 'ms');
}
await browser.close();
