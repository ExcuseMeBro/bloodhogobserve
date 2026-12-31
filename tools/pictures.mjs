// Takes the pictures in docs/ of the demo shop, light and dark: node tools/pictures.mjs ./bloodstat [only these, with commas]
// A visitor walks through demo/shop.html first, with the real SDK, for the replay. Needs Chrome.
import { createRequire } from 'node:module'; import { spawn, execFileSync } from 'node:child_process'; import fs from 'node:fs'; import http from 'node:http'; import os from 'node:os'; import path from 'node:path';
const need = createRequire(import.meta.url), { chromium } = need('playwright-core'), root = new URL('..', import.meta.url).pathname, port = +(process.env.PORT ?? 7890), home = 'http://localhost:' + port, wait = ms => new Promise(r => setTimeout(r, ms));
const only = (process.argv[3] ?? '').split(',').filter(Boolean), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pictures-')), server = spawn(process.argv[2], ['demo', '--data', dir + '/d', '--port', String(port)], { env: { ...process.env, BLOODSTAT_KEY: 'k' }, stdio: 'ignore' });
while (!await fetch(home + '/health').then(r => r.ok, () => false)) await wait(100);
const { token } = JSON.parse(fs.readFileSync(dir + '/d/settings.json')), api = async p => (await fetch(home + '/api/projects/1/' + p, { headers: { Authorization: 'Bearer k' } })).json();
const site = http.createServer((q, r) => { r.setHeader('content-type', 'text/html; charset=utf-8'); r.end(fs.readFileSync(root + 'demo/shop.html')); }).listen(0); await new Promise(r => site.once('listening', r));

const b = await chromium.launch({ channel: 'chrome' }), sizes = { viewport: { width: 1360, height: 850 }, deviceScaleFactor: 1.5 }, taken = [];
const shoot = async pages => {
  for (const colorScheme of ['light', 'dark']) {
    const w = await (await b.newContext({ ...sizes, colorScheme })).newPage(), end = colorScheme === 'dark' ? '-dark' : ''; await w.goto(home + '/login?key=k');
    for (const [name, to] of Object.entries(pages)) {
      if (only.length && !only.includes(name)) continue;
      await w.goto(home + to); await w.evaluate(() => document.fonts.ready); await wait(name === 'replay' || name === 'heatmaps' ? 1800 : 300);
      // The replay stops just after the first error.
      if (name === 'replay') { await w.evaluate(() => { const all = [...document.querySelectorAll('.moments button')], bad = all.find(x => x.dataset.bad); bloodstatPlayer.seek(+bad.dataset.at - +all[0].dataset.at + 500, false); }); await wait(900); }
      const file = `${root}docs/${name}${end}.png`; await w.screenshot({ path: file }); taken.push(file); console.log(name + end);
    }
  }
};
// Before anybody was there for real.
await shoot({ heatmaps: '/heatmaps?kind=clicks' });
const p = await b.newPage({ viewport: { width: 1280, height: 800 }, userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36' });
await p.addInitScript(() => Object.defineProperty(navigator, 'webdriver', { get: () => false }));
const tap = async (sel, ms = 900) => { const x = await p.locator(sel).first().boundingBox(); await p.mouse.move(x.x + x.width / 2, x.y + x.height / 2, { steps: 24 }); await wait(150); await p.mouse.down(); await p.mouse.up(); await wait(ms); };
await p.goto(`http://localhost:${site.address().port}/?api=${encodeURIComponent(home)}&token=${token}&mask=no`); await wait(1500);
await p.evaluate(() => console.log('shop ready, 6 products')); await wait(500);
await tap('[data-go=mirrors]', 1000); await tap('#try', 1300); await tap('#try', 1200); await tap('header a', 800); await tap('[data-go=garlic]', 800); await tap('#add', 700); await p.evaluate(() => console.warn('garlic: only 3 left')); await wait(300);
await tap('#basket', 800); await tap('[data-go=checkout]', 700); await tap('#name', 200); await p.keyboard.type('Vlad', { delay: 80 }); await tap('#village', 200); await p.keyboard.type('Bran', { delay: 80 }); await tap('#pay', 1500); await wait(3500); await p.close({ runBeforeUnload: true }); await wait(800); site.close();

const replay = (await api('session_recordings/')).results[0].id, trial = (await api('experiments/')).results[0].id, survey = (await api('surveys/')).results[0].id;
const mirror = (await api('error_tracking/issues/')).results.find(i => i.description.includes('reflection')).fingerprint, slow = "SELECT properties.$pathname AS page, quantile(0.75)(properties.$web_vitals_LCP_value) AS ms\nFROM events\nWHERE event = '$web_vitals'\nGROUP BY page\nHAVING count() > 5\nORDER BY ms DESC\nLIMIT 15";
const pages = { overview: '/?range=all', funnels: '/funnels?range=30d&s=%2F&s=added+to+basket&s=%2Fbasket&s=%2Fcheckout&s=order+paid', retention: '/retention', replay: `/replay?id=${replay}`, error: `/error?id=${mirror}`, experiment: `/experiment?id=${trial}`, survey: `/survey?id=${survey}`, flags: '/feature-flags', ai: '/ai', sql: '/sql?as=bars&q=' + encodeURIComponent(slow) };
await shoot(pages);
await b.close(); server.kill(); await wait(400); fs.rmSync(dir, { recursive: true });
// 256 colours are enough for these pages, and take a third of the space.
execFileSync('python3', ['-c', `import sys; from PIL import Image\nfor f in sys.argv[1:]: Image.open(f).convert('RGB').quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(f, optimize=True)`, ...taken]);
