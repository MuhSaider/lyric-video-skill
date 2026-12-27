// Layout QA: measure text/photo boxes per page at settled time, flag out-of-bounds and overlaps.
import { chromium } from 'playwright-core';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
import { findBrowser, requireBrowser } from './browser.mjs';
const EXE = requireBrowser('chrome');
const browser = await chromium.launch({ executablePath: EXE, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--allow-file-access-from-files', '--hide-scrollbars'] });
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 0.25 });
const page = await ctx.newPage();
page.on('pageerror', e => console.log('[pageerror]', e.message));
await page.goto(pathToFileURL(path.join(root, 'index.html')).href + '?clean=1', { waitUntil: 'load' });
await page.waitForFunction('window.OPENER && window.OPENER.ready', null, { timeout: 60000 });
const only = process.argv[2] ? process.argv[2].split(',').map(Number) : null;
for (let i = 0; i < 42; i++) {
  if (only && !only.includes(i)) continue;
  const res = await page.evaluate((i) => {
    const P = window.LIRIK.pages, p = P[i];
    const tb = p.kind === 'intro' ? 0 : (p.kind === 'outro' ? p.A : p.t0);
    window.OPENER.seek(tb + (p.kind === 'outro' ? 4.2 : (p.kind === 'intro' ? 3.2 : 2.6)));
    if (p.id === 40) window.OPENER.seek(185.2);
    const sheet = document.querySelector('#pg' + i + ' .sheet');
    const items = [];
    sheet.querySelectorAll('.t,.phw').forEach(el => {
      const isT = el.classList.contains('t');
      const sx = el.offsetLeft, sy = el.offsetTop, w = el.offsetWidth, h = el.offsetHeight;
      items.push({ type: isT ? 't' : 'p', label: isT ? (el.dataset.full || el.textContent).slice(0, 26) : (el.querySelector('img').getAttribute('src') || ''), l: sx, t: sy, w, h, font: isT ? el.className : '' });
    });
    const issues = [];
    for (const it of items) {
      if (it.l < -12 || it.l + it.w > 1934 || it.t < 20 || it.t + it.h > 1076) {
        if (!(it.type === 't' && /^(BAB|CHORUS|BRIDGE|HAL)/.test(it.label)))
          issues.push(`OOB ${it.type} "${it.label}" x=${it.l}..${it.l + it.w} y=${it.t}..${it.t + it.h}`);
      }
    }
    for (let a = 0; a < items.length; a++) for (let b = a + 1; b < items.length; b++) {
      const A = items[a], B = items[b];
      const ix = Math.max(0, Math.min(A.l + A.w, B.l + B.w) - Math.max(A.l, B.l));
      const iy = Math.max(0, Math.min(A.t + A.h, B.t + B.h) - Math.max(A.t, B.t));
      const area = ix * iy;
      const small = Math.min(A.w * A.h, B.w * B.h);
      if (area > 600 && area / small > 0.025) issues.push(`OVL ${A.type} "${A.label}" [${A.l},${A.t},${A.w}x${A.h}] x ${B.type} "${B.label}" [${B.l},${B.t},${B.w}x${B.h}] area=${Math.round(area)} (${(area / small * 100).toFixed(0)}%)`);
    }
    return { issues, items };
  }, i);
  if (res.issues.length) { console.log(`--- page ${i}`); res.issues.forEach(s => console.log('  ' + s)); }
}
console.log('done');
await browser.close();
