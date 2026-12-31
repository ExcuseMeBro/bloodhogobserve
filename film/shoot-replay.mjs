// Photographs the replay player, frame by frame: node shoot-replay.mjs BASE KEY PATH [seconds] [fps]
import { createRequire } from 'node:module'; import fs from 'node:fs';
const { chromium } = createRequire(import.meta.dirname + '/../tools/package.json')('playwright-core');
const [,, base, key, path, secs = '3.4', fps = '30'] = process.argv; fs.rmSync('shots/replay', { recursive: true, force: true }); fs.mkdirSync('shots/replay', { recursive: true });
const b = await chromium.launch({ channel: 'chrome', headless: true });
const p = await (await b.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2.4, colorScheme: 'light' })).newPage();
await p.goto(`${base}/login?key=${key}`); await p.goto(base + path); await p.waitForFunction(() => window.bloodstatPlayer); await p.waitForTimeout(800);
const m = await p.evaluate(() => { const start = bloodstatPlayer.player.getMetaData().startTime; return [...document.querySelectorAll('.moments button')].map(b => ({ at: +b.dataset.at - start, bad: !!b.dataset.bad, text: b.textContent, y: b.getBoundingClientRect().y, h: b.getBoundingClientRect().height })); });
const i = m.findIndex(x => x.bad), error = m[i], click = m[i - 1]; console.log(m.slice(0, 6));
const from = Math.max(0, click.at - 1150), n = Math.round(secs * fps);
await p.addStyleTag({ content: '.replayer-mouse,.replayer-mouse.active::after{transition:none!important;animation:none!important}.replayer-mouse.active::after{display:none}' });
let where = null;
for (let k = 0; k < n; k++) {
  await p.evaluate(ms => bloodstatPlayer.seek(ms, false), from + k * 1000 / fps); await p.evaluate(() => { document.querySelector('[data-play]').textContent = 'Pause'; return new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); });
  if (!where && from + k * 1000 / fps >= click.at) where = await p.evaluate(() => { const r = document.querySelector('.replayer-mouse').getBoundingClientRect(); return { x: r.x + 4, y: r.y + 2 }; });
  await p.screenshot({ path: `shots/replay/${String(k).padStart(3, '0')}.jpg`, type: 'jpeg', quality: 92 });
}
fs.writeFileSync('shots/replay.json', JSON.stringify({ fps: +fps, from, click: click.at, error: error.at, row: error.y + error.h / 2, ...where }));
console.log(fs.readFileSync('shots/replay.json', 'utf8')); await b.close();
