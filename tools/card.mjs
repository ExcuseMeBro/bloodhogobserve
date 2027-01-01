// Makes docs/card.png, the picture on top of the README and for posts, out of the pictures in docs/: node tools/card.mjs. Needs Chrome.
import { createRequire } from 'node:module'; import fs from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright-core'), root = new URL('..', import.meta.url).pathname, data = (f, t) => `data:${t};base64,${fs.readFileSync(root + f).toString('base64')}`, pic = n => `<img src="${data(`docs/${n}.png`, 'image/png')}">`;
const html = `<!doctype html><meta charset="utf-8"><style>
@font-face { font-family: Gabarito; src: url(${data('docs/gabarito.woff2', 'font/woff2')}); font-weight: 400 900 }
* { box-sizing: border-box; margin: 0 } body { width: 1600px; height: 900px; overflow: hidden; position: relative; background: #2b0b2e; color: #f1eaf7; font: 400 30px/1.35 Gabarito }
.pool { position: absolute; left: 0; bottom: 0; width: 1600px; height: 270px }
.text { position: absolute; left: 84px; top: 84px; width: 600px } .name { display: flex; gap: 16px; align-items: center; font-weight: 700; font-size: 34px } .name img { width: 58px }
h1 { font-size: 84px; line-height: .98; font-weight: 800; letter-spacing: -.025em; margin: 62px 0 28px } .text p { color: #d9cde6; text-wrap: balance }
.win { position: absolute; border-radius: 14px; overflow: hidden; box-shadow: 0 30px 70px rgb(0 0 0 / .5) } .win img { display: block; width: 100% }
.a { width: 900px; left: 756px; top: 74px } .b { width: 760px; left: 980px; top: 392px }
.msg { position: absolute; left: 640px; top: 560px; width: 440px; background: #fff; color: #17212b; border-radius: 20px 20px 20px 5px; padding: 18px 24px 20px; font-size: 23px; line-height: 1.36; box-shadow: 0 26px 60px rgb(0 0 0 / .5) } .msg b { display: block } .msg a { color: #2481cc }
.facts { position: absolute; left: 84px; bottom: 62px; display: flex; gap: 46px } .facts b { display: block; font-size: 46px; line-height: 1.05; font-weight: 800; letter-spacing: -.02em } .facts span { font-size: 21px; color: #ffe3e8 }
</style><svg class="pool" viewBox="0 0 1600 270" preserveAspectRatio="none"><path fill="#c8102e" d="M0 92C120 42 220 30 340 66s210 62 330 30 210-72 330-44 200 66 320 34 190-62 280-40V270H0Z"/></svg>
<div class="win a">${pic('overview')}</div><div class="win b">${pic('trace-dark')}</div>
<div class="text"><div class="name"><img src="${data('web/icon.svg', 'image/svg+xml')}">BloodHog Observe</div><h1>See where<br>it bleeds.</h1><p>Product analytics, logs, traces, metrics and alerts in Telegram. One program, one folder.</p></div>
<div class="msg"><b>🩸 Payments are declined</b>7 errors in the logs of payments, in the last 6 hours. The limit is 3.<br><a>stats.yourcompany.com/logs</a></div>
<div class="facts"><div><b>&lt;5 MB</b><span>the whole program</span></div><div><b>1</b><span>process, no database</span></div></div>`;
const b = await chromium.launch({ channel: 'chrome' }), p = await b.newPage({ viewport: { width: 1600, height: 900 } }); await p.setContent(html); await p.evaluate(() => document.fonts.ready); await p.screenshot({ path: root + 'docs/card.png' }); await b.close();
