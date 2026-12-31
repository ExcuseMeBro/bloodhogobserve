// Draws where people clicked, moved and scrolled, as blood on the page itself.
import { Replayer, load } from './player.js';

const box = document.querySelector('.heat'), sheet = box.querySelector('.sheet'), under = box.querySelector('.page'), canvas = box.querySelector('canvas'), kind = box.dataset.kind;
const number = new Intl.NumberFormat('en'), wait = ms => new Promise(r => setTimeout(r, ms)), clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const say = (n, one, more) => `${number.format(n)} ${n === 1 ? one : more}`;
const words = { clicks: ['click', 'clicks'], rage: ['rage click', 'rage clicks'], movement: ['stop of the mouse', 'stops of the mouse'], scrolling: ['page view', 'page views'] }[kind];

const heat = await (await fetch(box.dataset.from)).json();
/** Where people were: the size of their screen, the place, 1 or 2 if it stays there when the page scrolls, and how often. */
const places = []; for (let i = 0; i < heat.places.length; i += 5) { const [s, x, y, fixed, n] = heat.places.slice(i, i + 5); places.push({ s, w: heat.sizes[s][0], h: heat.sizes[s][1], x, y, fixed, n }); }
document.querySelector('[data-sum]').textContent = heat.all ? `${say(heat.all, ...words)} by ${say(heat.people, 'visitor', 'visitors')}` : `No ${words[1]} here in this period`;

// ---- The page behind it. Nothing of the site can run: the frame allows no scripts, and neither does our own page. ----
let frame = null, width = heat.width, height = heat.height;
const fromRecording = async shot => {
  const all = await load('/replay/file?id=' + encodeURIComponent(shot.id), shot.window);
  // Only the last whole picture of the page before the moment, and what changed after it.
  let from = all.findLastIndex(e => e.type === 2 && e.timestamp <= shot.at); if (from < 0) from = all.findIndex(e => e.type === 2);
  if (from < 0) return null;
  const meta = all.findLastIndex((e, i) => i < from && e.type === 4), until = Math.max(shot.at, all[from].timestamp);
  const events = [...(meta < 0 ? [] : [{ ...all[meta], timestamp: all[from].timestamp }]), ...all.slice(from).filter(e => e.timestamp <= until && e.type !== 4)];
  events.push({ type: 5, data: { tag: 'end', payload: {} }, timestamp: until + 1 });
  const player = new Replayer(events, { root: under, mouseTail: false, showWarning: false, loadTimeout: 2000 });
  await Promise.race([new Promise(r => player.on('fullsnapshot-rebuilded', r)), wait(3000)]);
  player.pause(until - events[0].timestamp);
  await wait(60);
  return player.iframe.contentDocument?.body?.childElementCount ? player.iframe : (under.replaceChildren(), null);
};
const fromShop = async ({ path, title, button }) => {
  const f = document.createElement('iframe'); f.sandbox = 'allow-same-origin';
  f.srcdoc = await (await fetch(new URL('shop.html', import.meta.url))).text(); under.append(f);
  await new Promise(r => { f.onload = r; });
  const $ = id => f.contentDocument.getElementById(id);
  f.contentDocument.querySelector('h1').textContent = title; $('go').textContent = button;
  $('big').append(($(path.slice(1)) ?? $('night-kit')).firstElementChild.cloneNode(true));
  return f;
};
for (const shot of heat.shots) {
  try { frame = await fromRecording(shot); } catch { under.replaceChildren(); }
  if (frame) { width = shot.width; height = shot.height || height; break; }
}
if (!frame && heat.shop) frame = await fromShop(heat.shop);
if (!frame) {
  const why = document.createElement('p'); why.className = 'why';
  why.textContent = !heat.record ? 'This page is empty because recording is off. Turn it on under Set up, and the page shows here after the next visit.' : heat.shots.length ? 'This page is empty because the start of its recordings is missing.' : `This page is empty because no visit to it was recorded on a ${matchMedia && heat.width < 768 ? 'phone' : 'computer'} yet.`;
  sheet.append(why);
}
const doc = frame?.contentDocument;
const size = (w, h, screen) => { frame.style.width = w + 'px'; frame.style.height = h + 'px'; doc.documentElement.style.setProperty('--blood-vh', screen / 100 + 'px'); };
const long = least => clamp(Math.max(doc.documentElement.scrollHeight, doc.body?.scrollHeight ?? 0), least, 20000);
if (frame) {
  frame.removeAttribute('width'); frame.removeAttribute('height'); frame.setAttribute('scrolling', 'no'); frame.tabIndex = -1; frame.title = 'The page';
  // The frame is as long as the page, so a part that is as high as the screen has to know how high that was.
  const px = s => s.replace(/(-?[\d.]+)[sdl]?vh\b/g, 'calc($1 * var(--blood-vh))');
  const fix = rules => { for (const r of rules) { if (r.cssRules?.length) fix(r.cssRules); if (r.style?.cssText.includes('vh')) r.style.cssText = px(r.style.cssText); } };
  for (const s of [...doc.styleSheets, ...(doc.adoptedStyleSheets ?? [])]) try { fix(s.cssRules); } catch { /* A file of another website. */ }
  for (const e of doc.querySelectorAll('[style*="vh"]')) e.style.cssText = px(e.style.cssText);
}

// ---- Every place on that page. People have screens of all sizes, so the page is laid out for each of the usual ----
// ---- ones, to see what stood at that place, and the heat goes to where the same thing is now.                 ----
let points = [], length = height;
const inside = (e, x, y) => { const r = e.getBoundingClientRect(); return { e, fx: r.width ? (x - r.left) / r.width : 0, fy: r.height ? (y - r.top) / r.height : 0 }; };
const locate = () => {
  if (!frame) {
    points = places.map(p => ({ x: p.x / p.w * width, y: p.fixed === 2 ? height - p.y : p.y, n: p.n }));
    length = Math.max(height, points.reduce((m, p) => Math.max(m, p.y + 60), 0)); return;
  }
  const sums = heat.sizes.map((s, i) => ({ i, w: s[0], h: s[1], n: 0 })); for (const p of places) sums[p.s].n += p.n;
  const usual = [...sums].sort((a, b) => b.n - a.n).slice(0, 14), away = (a, s) => Math.abs(a.w - s.w) * 5 + Math.abs(a.h - s.h), closest = sums.map(s => usual.reduce((a, b) => away(b, s) < away(a, s) ? b : a).i);
  const lengths = new Map(), found = [];
  for (const { i: nr, w, h } of usual) {
    const list = places.filter(p => closest[p.s] === nr); if (!list.length) continue;
    size(w, h, h); lengths.set(nr, long(h));
    if (kind === 'scrolling') { for (const p of list) found.push({ p, nr }); continue; }
    const x = p => p.x / p.w * w, still = list.some(p => p.fixed) ? [...doc.querySelectorAll('body *')].filter(e => /fixed|sticky/.test(doc.defaultView.getComputedStyle(e).position)) : [];
    for (const p of list) if (p.fixed) {
      const y = p.fixed === 2 ? h - p.y : p.y, hit = doc.elementFromPoint(x(p), y);
      const stuck = still.some(e => e.contains(hit)) ? null : still.find(e => { const r = e.getBoundingClientRect(), top = parseFloat(doc.defaultView.getComputedStyle(e).top) || 0; return x(p) >= r.left && x(p) <= r.right && y >= top && y <= top + r.height; });
      if (stuck) { const r = stuck.getBoundingClientRect(), top = parseFloat(doc.defaultView.getComputedStyle(stuck).top) || 0; found.push({ p, ...inside(stuck, x(p), r.top + y - top) }); } else found.push({ p, nr, ...(hit ? inside(hit, x(p), y) : {}) });
    }
    const same = w === width && h === height; size(w, lengths.get(nr), h);
    for (const [i, p] of list.entries()) if (!p.fixed) {
      const hit = same || i > 8000 ? null : doc.elementFromPoint(x(p), p.y);
      found.push(hit && hit !== doc.documentElement && hit !== doc.body ? { p, ...inside(hit, x(p), p.y) } : { p, nr, same });
    }
  }
  size(width, height, height); length = long(height); size(width, length, height);
  const boxes = new Map(), of = e => boxes.get(e) ?? boxes.set(e, e.getBoundingClientRect()).get(e);
  points = found.map(({ p, nr, same, e, fx, fy }) => {
    const r = e && of(e);
    if (r?.width) return { x: r.left + fx * r.width, y: r.top + fy * r.height, n: p.n };
    return { x: p.x / p.w * width, y: same ? p.y : p.y * length / lengths.get(nr), n: p.n };
  }).map(p => ({ ...p, x: clamp(p.x, 0, width), y: clamp(p.y, 0, length) }));
};

// ---- The blood ----
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const grain = (x, y) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };
const wobble = (x, y) => { const i = Math.floor(x), j = Math.floor(y), u = smooth(0, 1, x - i), v = smooth(0, 1, y - j); return (grain(i, j) * (1 - u) + grain(i + 1, j) * u) * (1 - v) + (grain(i, j + 1) * (1 - u) + grain(i + 1, j + 1) * u) * v; };
const reach = kind === 'movement' ? 34 : 21;

/** Drops that run together into pools. The more heat, the darker and thicker the blood. */
const pools = (g, W, H, q, k) => {
  const w = Math.round(W * q), h = Math.round(H * q), field = new Float32Array(w * h), R = reach * q;
  for (const p of points) {
    const cx = p.x * k * q, cy = p.y * k * q, x0 = Math.max(0, Math.ceil(cx - R)), x1 = Math.min(w - 1, Math.floor(cx + R)), y1 = Math.min(h - 1, Math.floor(cy + R));
    for (let y = Math.max(0, Math.ceil(cy - R)); y <= y1; y++) for (let x = x0; x <= x1; x++) { const r = ((x - cx) ** 2 + (y - cy) ** 2) / (R * R); if (r < 1) field[y * w + x] += p.n * (1 - r) * (1 - r); }
  }
  let most = 0; for (const d of field) if (d > most) most = d;
  if (!most) return;
  const edge = Math.max(.42, most * (kind === 'movement' ? .06 : .025)), top = Math.log1p(most / edge), image = g.createImageData(w, h), out = image.data;
  const thick = new Float32Array(w * h);
  for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i++) if (field[i] > edge * .2) { field[i] *= .87 + .26 * wobble(x / q / 13, y / q / 13); thick[i] = smooth(edge * .7, edge * 2.6, field[i]) + 1.4 * Math.log1p(field[i] / edge) / top; }
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    const i = y * w + x, d = field[i]; if (d <= edge * .2) continue;
    const o = i * 4, body = smooth(edge * .78, edge * 1.08, d), level = Math.log1p(d / edge) / top;
    // Light falls from the top left on a wet surface.
    const nx = (thick[i - 1] - thick[i + 1]) * 3.2 * q, ny = (thick[i - w] - thick[i + w]) * 3.2 * q, l = 1 / Math.hypot(nx, ny, 1), light = (-.5 * nx - .62 * ny + .6) * l, shine = Math.max(0, (-.33 * nx - .42 * ny + .845) * l) ** 60 * (Math.abs(nx) + Math.abs(ny) > .25 ? .85 : 0);
    const t = level * level, shade = .72 + .5 * light, r = (226 - 146 * t) * shade, gg = (18 - 14 * t) * shade, b = (44 - 26 * t) * shade;
    const rim = (1 - body) * smooth(edge * .34, edge * .74, d) * .62, a = body * (kind === 'movement' ? .5 + .4 * level : .76 + .12 * level);
    const all = a + rim * (1 - a);
    out[o] = (a * (r + (255 - r) * shine) + (all - a) * 255) / all; out[o + 1] = (a * (gg + (255 - gg) * shine) + (all - a) * 226) / all; out[o + 2] = (a * (b + (255 - b) * shine) + (all - a) * 230) / all; out[o + 3] = all * 255;
  }
  g.putImageData(image, 0, 0);
};

/** Blood that runs down the page. Every stream is a visitor out of the crowd, and ends where that visitor stopped. */
let depths = [];
const share = y => { let n = 0, all = 0; for (const p of depths) { all += p.n; if (p.y >= y) n += p.n; } return { n, all, part: all ? n / all : 0 }; };
const streams = (g, W, H, q, k) => {
  g.scale(q, q);
  const all = share(0).all, step = W < 500 ? 12 : 20, count = Math.max(1, Math.round(W / step)), sorted = [...depths].sort((a, b) => a.y - b.y);
  const at = part => { let n = part * all; for (const p of sorted) { n -= p.n; if (n < 0) return p.y; } return sorted.at(-1)?.y ?? 0; };
  if (!all) return;
  const paint = g.createLinearGradient(0, 0, 0, H); paint.addColorStop(0, '#7d0619'); paint.addColorStop(.35, '#b30d28'); paint.addColorStop(1, '#d8183a');
  for (const [grow, fill] of [[1.5, 'rgba(255,226,230,.6)'], [0, paint]]) {
    g.fillStyle = fill; g.beginPath();
    for (let i = 0; i < count; i++) {
      const x = (i + .5) * W / count + (grain(i, 3) - .5) * 4, thin = step * (.16 + .11 * grain(i, 7)) + grow, drop = thin * 1.45 + 1, end = clamp(at((i * .618034 + .31) % 1) * k, 26, H - 4 - drop);
      g.moveTo(x - step * .8, -2); g.quadraticCurveTo(x - thin, 6, x - thin, 26); g.lineTo(x - thin, end - drop * 2.4); g.quadraticCurveTo(x - thin, end - drop, x - drop, end); g.arc(x, end, drop, Math.PI, 0, true); g.quadraticCurveTo(x + thin, end - drop, x + thin, end - drop * 2.4); g.lineTo(x + thin, 26); g.quadraticCurveTo(x + thin, 6, x + step * .8, -2); g.closePath();
    }
    g.fill();
  }
  g.fillStyle = 'rgba(255,255,255,.42)';
  for (let i = 0; i < count; i++) { const x = (i + .5) * W / count + (grain(i, 3) - .5) * 4, end = clamp(at((i * .618034 + .31) % 1) * k, 26, H - 14); g.beginPath(); g.ellipse(x - 1.6, end - 1.5, 1.2, 2.6, .3, 0, 7); g.fill(); }
};

const mark = document.createElement('div'), tip = document.createElement('div'); mark.className = 'ring'; tip.className = 'tip';
let scale = 1;
const draw = () => {
  const room = box.clientWidth; scale = Math.min(1, room / width);
  const W = Math.round(width * scale), H = Math.round(length * scale), q = Math.min(devicePixelRatio || 1, 2, Math.sqrt(4e6 / (W * H)), 16000 / H);
  Object.assign(sheet.style, { width: W + 'px', height: H + 'px' }); Object.assign(under.style, { width: width + 'px', height: length + 'px', transform: `scale(${scale})` });
  canvas.width = Math.round(W * q); canvas.height = Math.round(H * q);
  const g = canvas.getContext('2d');
  sheet.querySelectorAll('.depth').forEach(e => e.remove());
  if (kind !== 'scrolling') return pools(g, W, H, q, scale);
  depths = points; streams(g, W, H, q, scale);
  for (const part of [.75, .5, .25]) {
    const sorted = [...depths].sort((a, b) => b.y - a.y); let n = part * share(0).all, y = 0; for (const p of sorted) { n -= p.n; if (n <= 0) { y = p.y; break; } }
    if (!y || y > length - 30 || (y - height) * scale < 20) continue;
    const e = document.createElement('div'); e.className = 'depth'; e.style.top = y * scale + 'px'; const b = document.createElement('b'); b.textContent = `${Math.round(part * 100)}% got this far`; e.append(b); sheet.append(e);
  }
};
const again = () => { locate(); draw(); };
again();
let later = 0; const soon = f => { clearTimeout(later); later = setTimeout(f, 120); };
// A page gets longer when its pictures come in.
doc?.addEventListener('load', () => soon(again), true); doc?.fonts?.ready.then(() => soon(again));
let was = box.clientWidth; new ResizeObserver(() => { if (box.clientWidth !== was) { was = box.clientWidth; soon(draw); } }).observe(box);

// ---- The number at a place ----
const show = e => {
  const r = sheet.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, px = x / scale, py = y / scale; if (x < 0 || y < 0 || x > r.width || y > r.height) return hide();
  let n = 0, all = heat.all, area = null, name = '';
  if (kind === 'scrolling') { const s = share(py); n = s.n; all = s.all; area = [0, py, width, 0]; } else {
    // A button counts as a whole. Elsewhere it is what is close by.
    const thing = kind === 'movement' ? null : doc?.elementFromPoint(px, py)?.closest('a, button, input, select, textarea, label, summary, [role=button]'), b = thing?.getBoundingClientRect(), near = 24 / scale;
    if (b && b.width * b.height < width * height / 3) { for (const p of points) if (p.x >= b.left - 1 && p.x <= b.right + 1 && p.y >= b.top - 1 && p.y <= b.bottom + 1) n += p.n; area = [b.left, b.top, b.width, b.height]; name = (thing.innerText || thing.getAttribute('aria-label') || thing.getAttribute('placeholder') || '').trim().split('\n')[0].slice(0, 40); }
    if (!n) { for (const p of points) if (Math.hypot(p.x - px, p.y - py) <= near) n += p.n; area = [px - near, py - near, near * 2, near * 2]; name = ''; }
    if (!n) return hide();
  }
  mark.className = kind === 'scrolling' ? 'ring level' : name || area[2] !== area[3] ? 'ring' : 'ring round';
  Object.assign(mark.style, { left: area[0] * scale + 'px', top: area[1] * scale + 'px', width: area[2] * scale + 'px', height: area[3] * scale + 'px' });
  const b = document.createElement('b'), d = document.createElement('div'), part = Math.round(n / all * 1000) / 10;
  b.textContent = kind === 'scrolling' ? part + '%' : say(n, ...words); d.textContent = kind === 'scrolling' ? `got this far, ${number.format(n)} of ${say(all, ...words)}` : `${part}% of all on this page`;
  tip.replaceChildren(b, d); if (name) { const t = document.createElement('div'); t.textContent = name; tip.prepend(t); }
  sheet.append(mark, tip);
  tip.style.left = clamp(x + 16 + tip.offsetWidth > r.width ? x - 16 - tip.offsetWidth : x + 16, 4, Math.max(4, r.width - tip.offsetWidth - 4)) + 'px'; tip.style.top = clamp(y - tip.offsetHeight - 12, 4, r.height) + 'px';
};
const hide = () => { mark.remove(); tip.remove(); };
sheet.addEventListener('pointermove', show); sheet.addEventListener('pointerdown', show); sheet.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') hide(); });
window.bloodstatHeat = { get points() { return points; }, get scale() { return scale; }, frame, width, get length() { return length; } };
box.dataset.ready = '';
