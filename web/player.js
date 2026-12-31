// Plays a recording. The file is a row of pieces: four bytes with a length, then that many bytes of gzip.
import { Replayer } from '@rrweb/replay';

const unzip = async bytes => new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
const binary = s => Uint8Array.from(s, c => c.charCodeAt(0));

// posthog-js zips the large parts of a snapshot once more, and writes them as text.
const open = async e => {
  if (!e.cv) return e;
  const inner = async v => typeof v === 'string' && v.charCodeAt(0) === 0x1f ? JSON.parse(await unzip(binary(v))) : v;
  if (typeof e.data === 'string') return { ...e, data: await inner(e.data) };
  const data = { ...e.data };
  for (const k of ['texts', 'attributes', 'removes', 'adds']) if (k in data) data[k] = await inner(data[k]);
  return { ...e, data };
};

/** All events of a recording, or those of one window. */
const load = async (url, only) => {
  const buf = await (await fetch(url)).arrayBuffer(), view = new DataView(buf), jobs = [];
  for (let at = 0; at + 4 <= buf.byteLength;) { const len = view.getUint32(at, true); jobs.push(unzip(buf.slice(at + 4, at + 4 + len))); at += 4 + len; }
  const pieces = (await Promise.all(jobs)).map(t => JSON.parse(t)).filter(p => !only || p.w === only);
  const events = (await Promise.all(pieces.flatMap(p => p.e).map(open))).filter(e => typeof e.timestamp === 'number');
  return events.sort((a, b) => a.timestamp - b.timestamp);
};

export { Replayer, load };

const play = async stage => {
const screen = stage.querySelector('.screen'), $ = s => stage.querySelector(s);
const clock = ms => { const s = Math.max(0, Math.round(ms / 1000)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };

const events = await load(stage.dataset.file);
// What the page wrote to its console stands between the other moments.
const list = document.querySelector('.moments'), errors = [...list.querySelectorAll('[data-bad] .soft')].map(e => e.textContent).filter(Boolean), plain = s => { try { const v = JSON.parse(s); return typeof v === 'string' ? v : s; } catch { return String(s); } };
for (const e of events.filter(e => e.type === 6 && e.data?.plugin === 'rrweb/console@1').slice(0, 500)) {
  const { level, payload } = e.data.payload ?? {}, b = document.createElement('button'), code = document.createElement('code');
  b.dataset.at = e.timestamp; code.textContent = [payload ?? []].flat().map(plain).join(' ').slice(0, 400);
  // The browser also writes down an error that nobody caught. That one is in the list already.
  if (code.textContent.startsWith('Uncaught ') && errors.some(e => code.textContent.includes(e))) continue;
  if (level === 'error') { b.dataset.bad = 1; code.className = 'bad'; }
  b.append(document.createElement('time'), code);
  list.insertBefore(b, [...list.children].find(x => +x.dataset.at > e.timestamp) ?? null);
}
if (events.length < 2 || !events.some(e => e.type === 2)) {
  screen.innerHTML = '<p style="color:#fff">The start of this recording is missing, so it can’t be played.</p>';
} else {
  const start = events[0].timestamp, total = events.at(-1).timestamp - start;
  const player = new Replayer(events, { root: screen, skipInactive: true, inactivePeriodThreshold: 5000, mouseTail: { strokeStyle: '#c8102e' }, showWarning: false, UNSAFE_replayCanvas: false, speed: 1 });
  const fit = () => {
    const { offsetWidth: w, offsetHeight: h } = player.iframe;
    if (!w || !h) return;
    const k = Math.min(screen.clientWidth / w, screen.clientHeight / h, 1.5);
    Object.assign(player.wrapper.style, { width: w + 'px', height: h + 'px', transform: `scale(${k})`, left: (screen.clientWidth - w * k) / 2 + 'px', top: (screen.clientHeight - h * k) / 2 + 'px' });
  };
  player.on('resize', fit); addEventListener('resize', fit); player.on('fullsnapshot-rebuilded', fit);
  let playing = false;
  const button = $('[data-play]'), bar = $('.track i'), track = $('.track'), time = $('[data-time]');
  const set = on => { playing = on; button.textContent = on ? 'Pause' : 'Play'; };
  const seek = (ms, go = playing) => { ms = Math.max(0, Math.min(total - 1, ms)); if (go) { player.play(ms); set(true); } else { player.pause(ms); set(false); } draw(); };
  const moments = [...document.querySelectorAll('.moments button')].map(b => ({ b, at: +b.dataset.at - start }));
  const draw = () => {
    const at = Math.min(total, player.getCurrentTime());
    bar.style.width = at / total * 100 + '%'; time.textContent = clock(at) + ' of ' + clock(total);
    let now = null; for (const m of moments) if (m.at <= at + 400) now = m;
    for (const m of moments) m.b.classList.toggle('on', m === now);
  };
  for (const m of moments) {
    m.b.addEventListener('click', () => seek(m.at - 800, true));
    const u = document.createElement('u'); u.style.left = Math.max(0, Math.min(100, m.at / total * 100)) + '%'; if (m.b.dataset.bad) u.className = 'bad'; track.append(u);
    m.b.querySelector('time').textContent = clock(m.at);
  }
  player.on('finish', () => set(false));
  button.addEventListener('click', () => { const at = player.getCurrentTime(); seek(at >= total - 50 ? 0 : at, !playing); });
  track.addEventListener('pointerdown', e => { const r = track.getBoundingClientRect(); seek((e.clientX - r.left) / r.width * total); });
  $('[data-speed]').addEventListener('click', e => { const next = { 1: 2, 2: 4, 4: 8, 8: 1 }[player.config.speed] ?? 1; player.setConfig({ speed: next }); e.target.textContent = next + '×'; });
  document.addEventListener('keydown', e => {
    if (e.target.closest('input, textarea, button')) return;
    if (e.key === ' ') { e.preventDefault(); button.click(); }
    if (e.key === 'ArrowLeft') seek(player.getCurrentTime() - 5000);
    if (e.key === 'ArrowRight') seek(player.getCurrentTime() + 5000);
  });
  setInterval(draw, 100);
  window.bloodstatPlayer = { player, seek, total };
  seek(+stage.dataset.at ? +stage.dataset.at - start - 2000 : 0, true); fit();
}
};

// The page with heatmaps uses the same file, and has no stage.
const stage = document.querySelector('.stage'); if (stage) play(stage);
