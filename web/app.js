// The pages work without this. It adds tooltips to charts, live events, and shortcuts.
const $ = (s, el = document) => el.querySelector(s), all = (s, el = document) => [...el.querySelectorAll(s)];
const number = new Intl.NumberFormat('en');

// A chart says in data-chart what it shows: labels, values, and the values of the period before.
for (const el of all('[data-chart]')) {
  const d = JSON.parse(el.dataset.chart), n = d.values.length;
  if (!n) continue;
  const cross = document.createElement('div'), tip = document.createElement('div');
  cross.className = 'cross'; tip.className = 'tip';
  const place = i => {
    const box = el.getBoundingClientRect(), x = n > 1 ? i / (n - 1) * box.width : box.width / 2;
    cross.style.left = x - 1 + 'px';
    tip.replaceChildren();
    const value = document.createElement('b'), when = document.createElement('div');
    value.textContent = number.format(d.values[i]) + (d.unit ? ' ' + d.unit : ''); when.textContent = d.labels[i];
    tip.append(value, when);
    if (d.before?.[i] != null) { const b = document.createElement('div'); b.textContent = number.format(d.before[i]) + ' in the period before'; tip.append(b); }
    el.append(cross, tip);
    tip.style.top = '14px';
    tip.style.left = Math.min(Math.max(8, x + 14 + tip.offsetWidth > box.width ? x - 14 - tip.offsetWidth : x + 14), box.width - tip.offsetWidth - 8) + 'px';
  };
  const off = () => { cross.remove(); tip.remove(); };
  let at = n - 1;
  el.tabIndex = 0;
  el.addEventListener('pointermove', e => { const box = el.getBoundingClientRect(); place(at = Math.max(0, Math.min(n - 1, Math.round((e.clientX - box.left) / box.width * (n - 1))))); });
  el.addEventListener('pointerleave', off);
  el.addEventListener('blur', off);
  el.addEventListener('keydown', e => { const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (step) { place(at = Math.max(0, Math.min(n - 1, at + step))); e.preventDefault(); } });
}

// Rows of a table that lead somewhere.
document.addEventListener('click', e => {
  const row = e.target.closest('tr[data-to]');
  if (!row || e.target.closest('a') || String(getSelection())) return;
  if (e.metaKey || e.ctrlKey) open(row.dataset.to); else location.href = row.dataset.to;
});

// New events drip in by themselves.
const live = $('[data-live]');
if (live) {
  const tick = async () => {
    if (!document.hidden) {
      try {
        const text = await (await fetch(live.dataset.live)).text(), next = document.createElement('tbody');
        next.innerHTML = text;
        const known = new Set(all('tr', live).map(r => r.dataset.id)), fresh = all('tr', next).filter(r => !known.has(r.dataset.id));
        if (fresh.length) { for (const r of fresh) r.className = 'fresh'; live.replaceChildren(...next.children); }
      } catch { /* The server is away. The next try may work. */ }
    }
    setTimeout(tick, 2000);
  };
  setTimeout(tick, 2000);
}

// Command-Enter asks the question. Tab writes spaces.
const sql = $('textarea[name=q]');
sql?.addEventListener('keydown', e => {
  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); sql.form.requestSubmit(); }
  if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); sql.setRangeText('  ', sql.selectionStart, sql.selectionEnd, 'end'); }
});

for (const b of all('[data-copy]')) b.addEventListener('click', async () => {
  await navigator.clipboard.writeText($(b.dataset.copy).innerText);
  const was = b.textContent; b.textContent = 'Copied'; setTimeout(() => { b.textContent = was; }, 1500);
});
