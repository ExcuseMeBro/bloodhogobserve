// The film, shot by shot. Every function draws one moment `t` (in seconds) and remembers nothing.
import fs from 'node:fs'; import path from 'node:path';
import { loadImage } from 'skia-canvas';
import { W, H, C, clamp, lerp, at, ease, spring, ring, rnd, text, width, box, circle, around, drop, DROP_AREA, wave, under, splash, tube, caption, Path2D } from './draw.mjs';
const here = import.meta.dirname, file = f => path.join(here, f);
const N = JSON.parse(fs.readFileSync(file('numbers.json')));
const shot = JSON.parse(fs.readFileSync(file('shots/overview.json'))), rows = JSON.parse(fs.readFileSync(file('shots/events.json')));
const img = {}; for (const n of ['overview-empty', 'events', 'events-empty', 'error']) img[n] = await loadImage(file(`shots/${n}.png`));
const replay = []; for (let i = 0; fs.existsSync(file(`shots/replay/${String(i).padStart(3, '0')}.jpg`)); i++) replay.push(file(`shots/replay/${String(i).padStart(3, '0')}.jpg`));
const replayMeta = fs.existsSync(file('shots/replay.json')) ? JSON.parse(fs.readFileSync(file('shots/replay.json'))) : null;
// Wet blood runs off the screen while the film begins. blood.py has drawn it.
const wet = []; for (let i = 0; fs.existsSync(file(`shots/intro/${String(i).padStart(3, '0')}.png`)); i++) wet.push(file(`shots/intro/${String(i).padStart(3, '0')}.png`));
export const INTRO = .62; const pour = new Map(), wetAt = t => Math.min(Math.floor(t * 60 + 1e-6), wet.length);
const loaded = new Map();
/** Pictures of the replay are read when they are needed, and only a few are kept. */
export const prepare = async film => { const t = film - INTRO, w = wetAt(film); if (wet[w] && !pour.has(w)) { pour.set(w, await loadImage(wet[w])); if (pour.size > 3) pour.delete(pour.keys().next().value); } const i = replayAt(t); if (i >= 0 && replay[i] && !loaded.has(i)) { loaded.set(i, await loadImage(replay[i])); if (loaded.size > 4) loaded.delete(loaded.keys().next().value); } };

/** When each shot starts. A beat is half a second. */
export const T = { crates: 0, drop: 2.5, dive: 3.65, code: 4.25, drain: 6.75, clicks: 9.25, errors: 10.75, replay: 12.25, race: 15.25, memory: 19.25, end: 22.25, stop: 25.75 };

// --- 1. Fifty boxes ------------------------------------------------------------------------------------------
const NAMES = 'clickhouse kafka postgres redis zookeeper web worker plugins capture temporal seaweedfs etcd valkey proxy livestream cymbal browserless recording api|feature flags|replay capture|capture ai|capture logs|temporal ui|temporal admin tools|temporal django worker|cymbal resolution|hypercache server|property defs|property defs ai|personhog router|personhog leader|personhog replica|personhog identity|personhog writer|personhog publisher|personhog changelog relay|personhog router leader|ingestion logs|ingestion traces|ingestion ai|ingestion error tracking|ingestion session replay|ingestion heatmaps consumer|ingestion heatmaps processor|ingestion analytics main|ingestion analytics historical|ingestion analytics overflow|ingestion analytics processor|ingestion warnings consumer|ingestion warnings processor'
  .split('|').flatMap((s, i) => i === 0 ? [...s.split(' ').slice(0, 17), 'recording api'] : [s]);
const COLS = 10, ROWS = 5, CW = 118, CH = 168, X0 = 96, FLOOR = 948, TOP = FLOOR - ROWS * CH;
export const landsAt = i => .1 + 1.62 * (i / 49) ** .52;
const slots = (() => { const heights = Array(COLS).fill(0), out = []; for (let i = 0; i < 50; i++) { const low = Math.min(...heights), free = [...heights.keys()].filter(k => heights[k] < ROWS && heights[k] <= low + 1); const k = free[Math.floor(rnd(i, 5) * free.length)]; out.push([k, heights[k]++]); } return out; })();
const crate = (c, i, x, y, dim) => {
  const w = CW - 6, h = CH - 6; box(c, x + 3, y + 3, w, h, 9, i % 3 === 1 ? '#36112f' : i % 3 === 2 ? '#2b0b2e' : '#321038');
  box(c, x + 3, y + 3, w, 15, [9, 9, 0, 0], '#4a2152');
  c.save(); c.globalAlpha = 1 - dim; const words = (NAMES[i] || '').split(' '); words.forEach((s, k) => text(c, s, x + 14, y + 46 + k * 21, 18, { font: 'Mid', fill: '#c9b3dd', track: 0 })); c.restore();
};
const room = c => { c.fillStyle = C.page; c.fillRect(0, 0, W, H); c.fillStyle = '#d9ceec'; c.fillRect(0, FLOOR, W, H - FLOOR); };
const LAND = T.drop + .02, DX = 1398, DR = Math.sqrt(COLS * CW * ROWS * CH * N.ours_mb / N.posthog_mb / DROP_AREA);
export const crates = (c, t) => {
  const dive = at(t, T.dive, T.code), z = Math.exp(Math.log(1200 / DR) * ease.in(dive)), k = (z - 1) / (1200 / DR - 1);
  // The camera ends in the middle of the small drop.
  c.save(); c.translate(lerp(DX, W / 2, Math.min(1, dive * 1.15)), lerp(FLOOR - DR, H / 2, Math.min(1, dive * 1.15))); c.scale(z, z); c.translate(-DX, -(FLOOR - DR));
  let shake = 0; for (let i = 0; i < 50; i++) { const s = t - landsAt(i); if (s > 0 && s < .3) shake += ring(s, 11, 16) * 2.4; }
  const slam = t - 1.86; shake += ring(slam, 9, 9) * 15; shake += ring(t - LAND, 8, 14) * 5;
  c.fillStyle = C.page; c.fillRect(-4000, -4000, 9000, 9000); c.save(); c.translate(0, shake); c.fillStyle = '#d9ceec'; c.fillRect(-4000, FLOOR, 9000, 6000);
  const dim = .82 * ease.out(at(t, 1.8, 2.05));
  // The pile becomes one block, so that the words on it are easy to read.
  if (dim > 0) { c.save(); c.globalAlpha = dim / .82; box(c, X0 + 3, TOP + 3, COLS * CW - 6, ROWS * CH - 6, 9, '#1d0620'); c.restore(); }
  for (let i = 0; i < 50; i++) {
    const [col, row] = slots[i], s = t - landsAt(i), x = X0 + col * CW, y = FLOOR - (row + 1) * CH; if (s < -.24) continue;
    const fall = s < 0 ? (1 - ((s + .24) / .24) ** 2) * -(y + 260) : 0, squash = s > 0 ? ring(s, 7, 13) * .09 : 0;
    around(c, x + CW / 2, y + CH, { sx: 1 + squash, sy: 1 - squash, dy: fall }, () => crate(c, i, x, y, dim));
    if (s > 0 && s < .28 && row === 0) for (let j = 0; j < 4; j++) { c.globalAlpha = .5 * (1 - s / .28); circle(c, x + (j < 2 ? -6 - s * 130 * rnd(i, j) : CW + 6 + s * 130 * rnd(i, j)), FLOOR - 6 - s * 60 * rnd(j, i), 9 * (1 - s / .3), '#cdbfe6'); c.globalAlpha = 1; }
  }
  const n = slots.filter((_, i) => landsAt(i) <= t).length;
  // The count stands beside the pile, where no box falls.
  if (t < 1.86) { c.save(); c.globalAlpha = (1 - at(t, 1.78, 1.86)) * at(t, -.2, -.04); text(c, 'PostHog', 1390, 300, 118); text(c, 'on your own server', 1395, 366, 50, { font: 'Mid', fill: C.soft }); if (n) { text(c, `${n}`, 1386, 640, 270, { track: -.04 }); text(c, n === 1 ? 'container' : 'containers', 1395, 716, 62, { font: 'Mid', fill: C.soft }); } c.restore(); }
  if (slam > 0) {
    const k = spring(slam, 3.4, 12), big = lerp(1.5, 1, k);
    c.save(); c.globalAlpha = at(slam, 0, .05); around(c, X0 + 40, FLOOR - 60, { s: big }, () => { text(c, N.posthog, X0 + 34, FLOOR - 54, 300, { fill: C.white, track: -.035 }); text(c, `${N.containers} containers`, X0 + 42, FLOOR - 330, 74, { font: 'Bold', fill: C.white }); }); text(c, 'PostHog', X0 + 40, TOP + 92, 84, { fill: C.white }); text(c, 'on your own server', X0 + 44, TOP + 150, 46, { font: 'Mid', fill: '#cdb6df' }); c.restore();
  }
  // The drop
  const s = t - LAND, y0 = FLOOR - DR;
  if (s > -.34) { const fall = s < 0 ? -(((-s) / .34) ** 1) * (1 - 0) * 1050 * (2 - (-s) / .34) / 1 : 0; const q = s > 0 ? ring(s, 6, 9) * .5 : 0; around(c, DX, FLOOR, { sx: 1 + q, sy: 1 - q, dy: fall }, () => drop(c, DX, y0, DR * (s < 0 ? 1.9 : 1), C.blood, s < 0 ? 1.5 : 1)); }
  splash(c, DX, FLOOR - 4, s, { n: 14, power: 430, r: 6, seed: 3 });
  if (s > 0) { const k = spring(s - .06, 3, 11), k2 = spring(s - .14, 3, 11); c.save(); c.globalAlpha = at(s, .04, .1); around(c, DX, FLOOR, { sx: lerp(.6, 1, k), sy: lerp(.4, 1, k) }, () => text(c, N.ours, DX + 34, FLOOR - 14, 168, { fill: C.blood, track: -.035 })); c.restore();
    c.save(); c.globalAlpha = at(s, .12, .18); text(c, 'Bloodstat', DX - 6, FLOOR - 176 + (1 - k2) * 40, 84); text(c, '1 file', DX - 3, FLOOR - 276 + (1 - k2) * 60, 50, { font: 'Mid', fill: C.soft }); c.restore(); }
  text(c, 'What you download. Areas drawn to scale.', X0 + 2, 1012, 30, { font: 'Mid', fill: C.soft, alpha: ease.out(at(t, 2.0, 2.3)), track: 0 });
  c.restore(); c.restore();
};

// --- 2. Two lines --------------------------------------------------------------------------------------------
const MONO = 'Menlo', CS = 47, LH = 84;
const code = (c, s, x, y, fill, alpha = 1) => { c.save(); c.font = `bold ${CS}px ${MONO}`; c.fillStyle = fill; c.globalAlpha *= alpha; c.textBaseline = 'alphabetic'; c.fillText(s, x, y); const w = c.measureText(s).width; c.restore(); return x + w; };
const swap = (c, x, y, before, after, s, w) => {
  // The old text drops out, and the new one comes in with blood behind it.
  const k = ease.io(at(s, 0, .28));
  if (s > 0) { c.save(); c.beginPath(); c.rect(x - 5, y - 60, (w + 10) * k, LH); c.clip(); box(c, x - 5, y - 53, w + 10, LH - 14, 12, C.blood); code(c, after, x, y, C.white); c.restore(); }
  c.save(); c.beginPath(); c.rect(x - 5 + (w + 10) * k, y - 70, 3000, LH + 20); c.clip(); code(c, before, x, y, '#f3b6c2'); c.restore();
};
export const SWAPS = [T.code + 1.0, T.code + 1.5];
export const codeShot = (c, t) => {
  c.fillStyle = C.blood; c.fillRect(0, 0, W, H);
  const s = t - T.code, k = spring(s + .1, 2.2, 9), leave = ease.in(at(t, T.drain - .1, T.drain + .45)), hit = SWAPS.reduce((a, q) => a + ring(t - q - .1, 8, 12), 0);
  const w = 1500, h = 560, x = (W - w) / 2, y = 128;
  around(c, W / 2, y + h / 2, { s: lerp(.8, 1, k), dy: (1 - k) * 420 + leave * 1100 + hit * 7, r: leave * .05 }, () => {
    box(c, x, y, w, h, 34, C.velvet); for (let i = 0; i < 3; i++) circle(c, x + 46 + i * 34, y + 44, 10, C.velvet3);
    const L = x + 64; let Y = y + 150; const plain = '#e7dcf2', key = '#b79be8';
    code(c, 'posthog', code(c, 'import ', L, Y, key), Y, plain); code(c, "'posthog-js'", code(c, ' from ', L + 14 * 28.3, Y, key), Y, '#f3b6c2');
    Y += LH * 1.42; let q = code(c, '(', code(c, 'posthog.init', L, Y, plain), Y, key); swap(c, q, Y, "'phc_9wV2xK…'", "'phc_qexgb7…'", t - SWAPS[0], 13 * 28.3); code(c, ', {', q + 13 * 28.3, Y, key);
    Y += LH; q = code(c, '  api_host: ', L, Y, plain); swap(c, q, Y, "'https://us.i.posthog.com'", "'https://stats.yourshop.com'", t - SWAPS[1], 28 * 28.3);
    Y += LH; code(c, '})', L, Y, key);
  });
  caption(c, 'Keep your PostHog SDK.', t, T.code + .12, SWAPS[0] - .12); caption(c, 'Change 2 lines.', t, SWAPS[0] + .02, T.drain + .1);
};

// --- 3. The product ------------------------------------------------------------------------------------------
const PX = 2.4, K = W / 1600;
// The curve of the pool chart, as the height at every x of the page.
const line = (() => { const out = new Float64Array(1601).fill(NaN); const add = pts => { for (let i = 1; i < pts.length; i++) { const [, x0, y0] = pts[i - 1], [, x1, y1] = pts[i]; for (let x = Math.ceil(x0); x <= x1; x++) if (x >= 0 && x <= 1600) out[x] = lerp(y0, y1, x1 === x0 ? 0 : (x - x0) / (x1 - x0)); } }; add(shot.pts.filter(p => p[0] === '.fill')); add(shot.pts.filter(p => p[0] === '.today')); let last = shot.pool.y + 236; for (let x = 1600; x >= 0; x--) { if (Number.isNaN(out[x])) out[x] = x < shot.pool.x ? out[Math.ceil(shot.pool.x) + 1] ?? last : last; else last = out[x]; } return out; })();
const curveAt = x => { const q = clamp(x, 0, 1599.9), i = Math.floor(q); return lerp(line[i], line[i + 1], q - i); };
const LEVEL = 790; // where the surface is in the shots after this one
/** Where the blood is while it goes from the top of the picture to the chart. */
const surface = (x, t) => {
  const s = t - T.drain, sink = ease.io(at(s, 0, .95)), flat = lerp(-140, curveY(330), sink), join = ease.io(at(s, .55, 1.25)), slosh = 60 * Math.exp(-2.6 * Math.max(0, s - .2)) * at(s, 0, .2);
  return lerp(flat + wave(x, t, 26, slosh), curveY(curveAt(viewX(x))) + wave(x, t, 3.2, slosh * .12), join);
};
const cam = t => { const k = ease.io(at(t, T.drain + .2, T.clicks)); return { z: lerp(1.2, 1.56, k), x: lerp(0, 212, k), y: lerp(0, 58, k) }; };
let view = { z: K, x: 0, y: 0 }; const curveY = y => (y - view.y) * view.z, viewX = x => x / view.z + view.x;
const counted = (s, k) => { const m = s.match(/^([\d,.]+)(.*)$/); if (!m) return s; const n = parseFloat(m[1].replace(/,/g, '')) * k; return Math.round(n).toLocaleString('en-US') + m[2]; };
export const overviewShot = (c, t) => {
  view = cam(t); const s = t - T.drain;
  c.fillStyle = C.page; c.fillRect(0, 0, W, H); c.save(); c.scale(view.z, view.z); c.translate(-view.x, -view.y); c.drawImage(img['overview-empty'], 0, 0, 1600, 900);
  const up = ease.out(at(s, .45, 1.7));
  shot.figures.forEach((f, i) => { const v = i === 3 ? `${Math.floor(63 * up / 60) ? '1 m ' : ''}${Math.round(63 * up) % 60} s` : counted(f.text, up); c.font = '38px Bold'; c.fillStyle = C.ink; c.letterSpacing = '-0.76px'; c.fillText(v, f.x, f.y + 30.5); });
  c.restore();
  under(c, 0, W, H, x => surface(x, t), C.blood, 4);
  // The days, on the floor of the chart
  const f = ease.out(at(s, 1.1, 1.5)); if (f > 0) { c.save(); c.globalAlpha = f; const y = curveY(shot.pool.y + 236), h = 28 * view.z; c.fillStyle = C.clot; c.fillRect(0, y, W, h); for (const d of shot.days) text(c, d.text, (d.x - view.x + d.w / 2) * view.z, y + h * .68, 13.5 * view.z, { font: 'Mid', fill: '#f6d9df', align: 'center', track: 0 }); c.restore(); }
  caption(c, 'Every visitor.', t, T.drain + .75, T.clicks - .12, { y: 890, size: 190 });
};
const band = (c, t, from, hits = []) => { const k = ease.io(at(t, from - .3, from + .25)); const kick = hits.reduce((a, q) => a + ring(t - q, 3.2, 5) * 13, 0); under(c, 0, W, H, x => lerp(H * .52, LEVEL, k) + wave(x, t, 12, 0) + kick * Math.sin(x * .0052 + 1.1), C.blood, 6); };
/** Rows that arrive on top and push the rest down, into the blood. */
export const CLICKS = Array.from({ length: 10 }, (_, i) => T.clicks + .125 + i * .125);
export const clicksShot = (c, t) => {
  const s = t - T.clicks, z = lerp(1.82, 1.72, ease.out(at(s, 0, 1.4))), x0 = lerp(500, 484, ease.out(at(s, 0, 1.4))), y0 = lerp(34, 28, ease.out(at(s, 0, 1.4))), rh = rows.rows[0].h, first = rows.rows[0].y;
  c.fillStyle = C.page; c.fillRect(0, 0, W, H); c.save(); c.scale(z, z); c.translate(-x0, -y0);
  const done = CLICKS.reduce((a, q) => a + ease.out(at(t, q, q + .13)), 0), offset = -(CLICKS.length - done) * rh;
  c.save(); c.beginPath(); c.rect(0, first, 1600, 1200); c.clip(); c.drawImage(img.events, 0, 0, 3840, 2160, 0, 0, 1600, 900);
  c.fillStyle = C.page; c.fillRect(rows.table[0].x, first, 1300, 900);
  c.drawImage(img.events, rows.table[0].x * PX, first * PX, rows.table[0].w * PX, (900 - first) * PX, rows.table[0].x, first + offset, rows.table[0].w, 900 - first);
  CLICKS.forEach((q, i) => { const a = 1 - at(t, q + .05, q + .75); if (t > q && a > 0) { c.globalAlpha = a * .3; c.fillStyle = C.blood; c.fillRect(rows.table[0].x, first + offset + (CLICKS.length - 1 - i) * rh, rows.table[0].w, rh); c.globalAlpha = 1; } });
  c.restore();
  c.drawImage(img['events-empty'], 0, 0, 1600 * PX, first * PX, 0, 0, 1600, first); c.drawImage(img.events, 0, 0, 372 * PX, 900 * PX, 0, 0, 372, 900); c.restore();
  band(c, t, T.clicks, CLICKS.filter((_, i) => i % 3 === 0)); caption(c, 'Every click.', t, T.clicks + .02, T.errors - .1, { y: 985, size: 160 });
};
export const errorsShot = (c, t) => {
  const s = t - T.errors, k = spring(s + .05, 2.4, 10), z = lerp(2.42, 2.26, ease.out(at(s, 0, 1.5)));
  c.fillStyle = C.page; c.fillRect(0, 0, W, H); c.save(); c.translate(0, (1 - k) * 160 + ring(s, 8, 9) * 9); c.scale(z, z); c.translate(-216, -8); c.drawImage(img.error, 0, 0, 1600, 900); c.restore();
  band(c, t, T.errors - 2, [T.errors]); caption(c, 'Every error.', t, T.errors + .02, T.replay - .1, { y: 985, size: 160 });
};
export const REPLAY = { from: replayMeta?.from ?? 0, click: T.replay + (replayMeta ? (replayMeta.click - replayMeta.from) / 1000 : 1), error: T.replay + (replayMeta ? (replayMeta.error - replayMeta.from) / 1000 : 1.4) };
const replayAt = t => replayMeta && t >= T.replay - .02 && t < T.race + .3 ? clamp(Math.floor((t - T.replay) * replayMeta.fps), 0, replay.length - 1) : -1;
export const replayShot = (c, t) => {
  const s = t - T.replay, i = replayAt(t), e = t - REPLAY.error, whip = ease.io(at(e, .06, .42)), pic = loaded.get(i);
  const z = lerp(lerp(1.42, 1.5, ease.out(at(s, 0, 1.2))), 2.72, whip), fx = lerp(lerp(724, 800, at(s, 0, 1.6)), 1398, whip), fy = lerp(372, replayMeta?.row ?? 200, whip);
  c.fillStyle = C.page; c.fillRect(0, 0, W, H); c.save(); c.translate(W / 2, lerp(410, 400, whip) + ring(e, 9, 8) * 12); c.scale(z, z); c.translate(-fx, -fy); if (pic) c.drawImage(pic, 0, 0, 1600, 900);
  // The ring of a click, as the player shows it
  if (replayMeta) { const q = at(t, REPLAY.click, REPLAY.click + .45); if (q > 0 && q < 1) { c.globalAlpha = .7 * (1 - q); circle(c, replayMeta.x, replayMeta.y, lerp(8, 34, ease.out(q)), C.blood); c.globalAlpha = 1; } }
  c.restore();
  band(c, t, T.errors - 2, [REPLAY.error]); caption(c, 'And the replay.', t, T.replay + .02, T.race - .12, { y: 985, size: 160 });
};

// --- 4. The race ---------------------------------------------------------------------------------------------
const ends = list => { let a = 0; return list.map(ms => (a += ms) / 1000); };
const OURS = ends(N.questions.map(q => q.ours)), THEIRS = ends(N.questions.map(q => q.posthog));
export const GO = T.race + 1.0, JUMP = T.race + 2.1;
/** Seconds on the clock. After a while the clock of the slow one runs faster, so that nobody has to wait. */
export const clockAt = t => { const s = t - GO; if (s <= 0) return 0; const j = JUMP - GO, end = THEIRS.at(-1); if (s < j) return Math.min(s, end); return Math.min(end, j + (end - j) * ease.io(at(t, JUMP, JUMP + .95))); };
const DONE = (() => { let lo = GO, hi = T.memory; for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (clockAt(m) < THEIRS.at(-1) - 1e-6) lo = m; else hi = m; } return hi; })();
const rack = (c, t, x, y, w, done, now, name, fill, total) => {
  const n = done.length, gap = 26, tw = (w - gap * (n - 1)) / n, th = 226;
  for (let i = 0; i < n; i++) {
    const start = i ? done[i - 1] : 0, level = clamp((now - start) / (done[i] - start)) * .8, s = now - done[i];
    tube(c, x + i * (tw + gap), y, tw, th, { level, t: t + i, fill, glass: '#4b2254', cap: C.cap, amp: level >= .8 ? 14 : 34, capH: 26 });
  }
  const over = now >= done.at(-1), v = Math.min(now, done.at(-1));
  text(c, name, x, y - 62, 66, { fill: C.white }); const label = v < 10 ? v.toFixed(2) : v.toFixed(1); text(c, `${label} s`, x + w, y - 58, 118, { fill: over ? C.white : '#cdb6df', align: 'right', track: -.03 });
};
export const raceShot = (c, t) => {
  const s = t - T.race, k = spring(s + .06, 2.4, 10), now = clockAt(t), fast = Math.min(now, OURS.at(-1));
  c.fillStyle = C.velvet; c.fillRect(0, 0, W, H);
  const lift = ease.io(at(s, .72, 1.0));
  const won = t - DONE - .12, gone = ease.in(at(won, -.1, .05));
  c.save(); c.globalAlpha = 1 - gone; c.translate(0, (1 - k) * 120 - gone * 60); text(c, `${N.events} events.`, W / 2, lerp(520, 128, lift), lerp(230, 84, lift), { fill: C.white, align: 'center', track: -.03 }); c.restore();
  if (lift < 1) caption(c, '10 questions.', t, T.race + .28, T.race + .74, { y: 740, size: 170, fill: '#e98ca0' });
  if (won > 0) { const q = spring(won, 3, 10); c.save(); c.globalAlpha = at(won, 0, .06); around(c, W / 2, 120, { s: lerp(1.7, 1, q) }, () => text(c, N.times_faster, W / 2, 152, 128, { fill: '#ff5d78', align: 'center', track: -.03 })); c.restore(); }
  if (lift > 0) { c.save(); c.globalAlpha = lift; const dy = (1 - lift) * 160, x = 150, w = W - 300; rack(c, t, x, 334 + dy, w, OURS, fast, 'Bloodstat', C.blood); rack(c, t, x, 742 + dy * 1.5, w, THEIRS, now, 'PostHog', '#cdb6df'); c.restore(); text(c, N.race_note, W / 2, 1040, 27, { font: 'Mid', fill: '#a98fbb', align: 'center', track: 0, alpha: lift }); }
};

// --- 5. Doing nothing ----------------------------------------------------------------------------------------
export const memoryShot = (c, t) => {
  const s = t - T.memory; room(c); const k = spring(s + .05, 2.2, 9), fill = ease.io(at(s, .3, 1.35)), few = spring(s - 1.62, 3, 10);
  text(c, 'Memory', 96, 300 + (1 - k) * 120, 150); text(c, 'when nothing happens', 102, 372 + (1 - k) * 160, 56, { font: 'Mid', fill: C.soft });
  const w = 400, h = 700, y = 206, x1 = 890, x2 = 1412;
  around(c, x1 + w / 2, 960, { dy: (1 - spring(s + .02, 2.2, 9)) * 700 }, () => tube(c, x1, y, w, h, { level: fill * .9, t, fill: C.velvet, glass: '#fff', edge: '#8b76a6', capH: 74, amp: 9 + 30 * (1 - at(s, 1, 2)) }));
  around(c, x2 + w / 2, 960, { dy: (1 - spring(s - .08, 2.2, 9)) * 700 }, () => tube(c, x2, y, w, h, { level: 0, t, edge: '#8b76a6', capH: 74, inside: () => { const f = s - 1.05, r = Math.sqrt((w * (h * .9 - w / 2) + Math.PI * w * w / 8) * N.ours_memory_mb / 1024 / N.posthog_memory_gb / DROP_AREA); if (f > 0) { const yb = y + h - r - 9, q = Math.min(1, f / .3), py = lerp(y - 40, yb, q * q), z = f > .3 ? ring(f - .3, 6, 9) * .4 : 0; around(c, x2 + w / 2, yb + r, { sx: 1 + z, sy: 1 - z }, () => drop(c, x2 + w / 2, py, f < .3 ? r * 1.8 : r, C.blood, f < .3 ? 1.4 : 1)); splash(c, x2 + w / 2, yb + r, f - .3, { n: 10, power: 300, r: 5, seed: 8 }); } } }));
  const now = (N.posthog_memory_gb * fill); text(c, `${now.toFixed(1)} GB`, x1 + w / 2, 470 + (1 - at(s, .3, .5)) * 0, 104, { fill: fill > .72 ? C.white : C.ink, align: 'center', alpha: at(s, .3, .42), track: -.035 }); text(c, 'PostHog', x1 + w / 2, 800, 58, { font: 'Bold', fill: C.white, align: 'center', alpha: at(fill, .3, .42) });
  c.save(); c.globalAlpha = at(s, 1.4, 1.46); around(c, x2 + w / 2, 560, { s: lerp(.7, 1, spring(s - 1.38, 3, 11)) }, () => { text(c, N.ours_memory, x2 + w / 2, 640, 128, { fill: C.blood, align: 'center', track: -.035 }); text(c, 'Bloodstat', x2 + w / 2, 712, 58, { font: 'Bold', align: 'center' }); }); c.restore();
  if (s > 1.62) { c.save(); c.globalAlpha = at(s, 1.62, 1.7); around(c, 100, 640, { s: lerp(.6, 1, few) }, () => { text(c, N.times_less, 96, 660, 196, { fill: C.blood, track: -.04 }); text(c, 'less', 104, 780, 120, { fill: C.blood }); }); c.restore(); }
  N.memory_note.forEach((l, i) => text(c, l, 102, 1000 + i * 36, 27, { font: 'Mid', fill: C.soft, track: 0, alpha: ease.out(at(s, .3, .6)) }));
};

// --- 6. The name ---------------------------------------------------------------------------------------------
const mark = new Path2D(fs.readFileSync(file('../web/wordmark.txt'), 'utf8').trim());
export const HIT = T.end + .42;
export const endShot = (c, t) => {
  c.fillStyle = C.page; c.fillRect(0, 0, W, H); const s = t - HIT, cx = W / 2, cy = 470, z = 3.72;
  if (s < 0) { const q = at(t, T.end, HIT); drop(c, cx, lerp(-160, cy, q * q), 26, C.blood, 1.35); return; }
  const k = spring(s, 2.8, 8); c.save(); c.translate(cx, cy + 40); c.scale(z * lerp(.2, 1, k) * (1 + ring(s, 5, 7) * .05), z * lerp(.2, 1, k) * (1 - ring(s, 5, 7) * .08)); c.translate(-3 - 433 / 2, 34); c.fillStyle = C.blood; c.fill(mark); c.restore();
  splash(c, cx, cy, s, { n: 44, power: 1500, r: 17, spread: 2.1, seed: 21, life: 1.3 });
  const a = spring(s - .55, 2.6, 10), b = ease.out(at(s, .95, 1.25));
  if (s > .55) text(c, 'Written in Blood.', cx, 740 + (1 - a) * 70, 92, { align: 'center', alpha: at(s, .55, .62) });
  text(c, 'github.com/ogentoai/bloodstat', cx, 850, 52, { font: 'Mid', fill: C.soft, align: 'center', alpha: b, track: 0 });
};

/** The film at a time, with the blood of the beginning over it. */
export const draw = (c, film) => { play(c, film - INTRO); const w = pour.get(wetAt(film)); if (w) c.drawImage(w, 0, 0); };
const play = (c, t) => {
  if (t < T.code) crates(c, t); else if (t < T.drain) codeShot(c, t);
  else if (t < T.clicks) { overviewShot(c, t); if (t < T.drain + .5) { c.save(); c.beginPath(); c.rect(0, 0, W, H); c.clip(); overlayCode(c, t); c.restore(); } }
  else if (t < T.errors) clicksShot(c, t); else if (t < T.replay) errorsShot(c, t); else if (t < T.race) replayShot(c, t); else if (t < T.memory) raceShot(c, t); else if (t < T.end) memoryShot(c, t); else endShot(c, t);
};
/** The card of the second shot sinks away while the blood goes down. */
const overlayCode = (c, t) => { const leave = ease.in(at(t, T.drain, T.drain + .5)); c.save(); c.translate(0, leave * 1200); c.beginPath(); c.rect(0, 0, W, 760); c.clip(); const save = c.fillRect; c.fillRect = () => {}; codeShot(c, T.drain - .11); c.fillRect = save; c.restore(); };
