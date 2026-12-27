import { chromium } from 'playwright-core';
import { requireBrowser } from './browser.mjs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const browser = await chromium.launch({ executablePath: requireBrowser('chrome'), headless: true, args: ['--no-sandbox','--allow-file-access-from-files'] });
const page = await (await browser.newContext({ viewport: { width: 1920, height: 1080 } })).newPage();
await page.goto(pathToFileURL(path.join(root, 'index.html')).href + '?clean=1', { waitUntil: 'load' });
await page.waitForFunction('window.OPENER && window.OPENER.ready');
const res = await page.evaluate(() => {
  const P = window.LIRIK.pages, out = [];
  for (let i = 0; i < P.length; i++) {
    const p = P[i]; const tb = p.kind === 'intro' ? 0 : (p.kind === 'outro' ? p.A : p.t0);
    window.OPENER.seek(p.id === 40 ? 185.2 : tb + 2.6);
    document.querySelectorAll('#pg' + i + ' .t').forEach(e => {
      const r = e.offsetLeft + e.offsetWidth, b = e.offsetTop + e.offsetHeight;
      const hand = e.classList.contains('hand');
      if (r > 1878 || e.offsetLeft < 34 || e.offsetTop < 28 || b > 1062) out.push(`p${i} ${hand ? 'HAND' : ''} "${e.textContent.slice(0, 24)}" x=${e.offsetLeft}..${r} y=${e.offsetTop}..${b}`);
    });
    document.querySelectorAll('#pg' + i + ' .phw').forEach(e => {
      const r = e.offsetLeft + e.offsetWidth, b = e.offsetTop + e.offsetHeight;
      if (r > 1890 || e.offsetLeft < 30 || e.offsetTop < 28 || b > 1055) out.push(`p${i} PHOTO ${e.offsetLeft}..${r} y=${e.offsetTop}..${b}`);
    });
  }
  return out;
});
res.forEach(s => console.log(s));
await browser.close();
