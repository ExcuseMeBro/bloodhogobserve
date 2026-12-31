// Takes pictures of the real product for the film: node shoot.mjs BASE KEY OUTDIR
import { createRequire } from 'node:module'; import fs from 'node:fs';
const { chromium } = createRequire(import.meta.dirname + '/../tools/package.json')('playwright-core');
const [,, base, key, out = 'shots', only = ''] = process.argv; fs.mkdirSync(out, { recursive: true });
const b = await chromium.launch({ channel: 'chrome', headless: true });
const ctx = await b.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2.4, colorScheme: 'light' });
const p = await ctx.newPage(); const want = n => !only || only.split(',').includes(n);
await p.goto(`${base}/login?key=${key}`);
const open = async path => { await p.goto(base + path); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(200); };
const boxes = sel => p.evaluate(sel => [...document.querySelectorAll(sel)].map(e => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, text: e.textContent }; }), sel);
if (want('overview')) {
  await open('/?range=all'); await p.screenshot({ path: `${out}/overview.png` });
  const geo = await p.evaluate(() => {
    const f = document.querySelector('.pool'), r = f.getBoundingClientRect(), pts = [];
    for (const sel of ['.fill', '.today']) { const path = f.querySelector(sel); if (!path) continue; const d = path.getAttribute('d').replace(/V237H.*Z/, ''); const e = document.createElementNS('http://www.w3.org/2000/svg', 'path'); e.setAttribute('d', d); const n = e.getTotalLength(); for (let i = 0; i <= 600; i++) { const q = e.getPointAtLength(n * i / 600); pts.push([sel, r.x + q.x / 1000 * r.width, r.y + q.y / 264 * r.height]); } }
    return { pool: { x: r.x, y: r.y, w: r.width, h: r.height }, pts };
  });
  geo.figures = await boxes('.figure b'); geo.days = await boxes('.pool .day'); geo.now = await boxes('.now');
  await p.addStyleTag({ content: '.pool .fill,.pool .today,.pool .floor,.pool .before,.pool .day,.figure b{visibility:hidden}' });
  await p.screenshot({ path: `${out}/overview-empty.png` }); fs.writeFileSync(`${out}/overview.json`, JSON.stringify(geo));
}
if (want('events')) {
  await open('/events'); const rows = await boxes('tbody tr'); fs.writeFileSync(`${out}/events.json`, JSON.stringify({ rows, head: await boxes('thead'), table: await boxes('table') }));
  await p.screenshot({ path: `${out}/events.png` }); await p.addStyleTag({ content: 'tbody{visibility:hidden}' }); await p.screenshot({ path: `${out}/events-empty.png` });
}
if (want('error')) { await open('/errors'); await p.screenshot({ path: `${out}/errors.png` }); const to = await p.evaluate(() => document.querySelector('tr[data-to]').dataset.to); await open(to); await p.screenshot({ path: `${out}/error.png` }); }
if (want('replay')) { await open('/replays'); await p.screenshot({ path: `${out}/replays.png` }); const to = await p.evaluate(() => document.querySelector('tr[data-to]').dataset.to); await open(to); await p.waitForTimeout(1500); await p.screenshot({ path: `${out}/replay.png` }); console.log(to); }
await b.close();
