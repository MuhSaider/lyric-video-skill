// browser.mjs — cari executable Chromium secara portabel (Linux/macOS/Windows).
import { existsSync, readdirSync, statSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execSync } from 'node:child_process';

function walkCandidates(base, kind) {
  const out = [];
  let dirs = [];
  try { dirs = readdirSync(base).sort().reverse(); } catch { return out; }
  for (const d of dirs) {
    if (kind !== 'chrome' && d.startsWith('chromium_headless_shell-')) {
      out.push(path.join(base, d, 'chrome-headless-shell-linux64', 'chrome-headless-shell'),
               path.join(base, d, 'chrome-linux', 'headless_shell'),
               path.join(base, d, 'chrome-win', 'headless_shell.exe'));
    }
    if (kind !== 'shell' && d.startsWith('chromium-')) {
      out.push(path.join(base, d, 'chrome-linux64', 'chrome'),
               path.join(base, d, 'chrome-linux', 'chrome'),
               path.join(base, d, 'chrome-mac', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'),
               path.join(base, d, 'chrome-win', 'chrome.exe'),
               path.join(base, d, 'chrome-win64', 'chrome.exe'));
    }
  }
  return out;
}

export function findBrowser(kind = 'shell') {
  const env = process.env.RENDER_BROWSER || process.env.CHROME;
  if (env && existsSync(env)) return env;
  const bases = [process.env.PLAYWRIGHT_BROWSERS_PATH, path.join(os.homedir(), '.cache', 'ms-playwright'),
                 path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright'),
                 path.join(os.homedir(), 'AppData', 'Local', 'ms-playwright')].filter(Boolean);
  for (const b of bases) for (const c of walkCandidates(b, kind)) if (existsSync(c)) return c;
  // fallback: browser lain yang terpasang di sistem
  for (const bin of ['chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable', 'chrome']) {
    try { const p = execSync(`command -v ${bin}`, { shell: '/bin/bash', stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim();
      if (p && existsSync(p)) return p; } catch {}
  }
  return null;
}

export function requireBrowser(kind = 'shell') {
  const p = findBrowser(kind);
  if (!p) {
    console.error('Chromium tidak ditemukan. Jalankan:  npx playwright-core install chromium  (atau set RENDER_BROWSER=/path/ke/chrome)');
    process.exit(1);
  }
  return p;
}
