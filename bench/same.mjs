// Checks that two servers gave the same answers: node bench/same.mjs bloodstat.json posthog.json
import fs from 'node:fs';
const [a, b] = process.argv.slice(2, 4).map(f => JSON.parse(fs.readFileSync(f)));
// Times are written in different ways, and sums of money may differ in the last digits.
const plain = v => typeof v === 'number' ? v : v === null ? '' : String(v).replace(/^(\d{4}-\d\d-\d\d)[T ]00:00:00.*$/, '$1').replace(/^(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d:\d\d).*$/, '$1 $2');
const close = (x, y, room) => typeof x === 'number' && typeof y === 'number' ? Math.abs(x - y) <= room * Math.max(1, Math.abs(x), Math.abs(y)) : x === y;
// Rows with the same place in the order may come in any order.
const sorted = rows => rows.map(r => r.map(plain)).sort((x, y) => JSON.stringify(x) < JSON.stringify(y) ? -1 : 1);
let bad = 0;
for (const [i, q] of a.entries()) {
  // PostHog estimates a percentile from a sample of 8,192 values. Bloodstat counts them all.
  const room = q.name.includes('percentile') ? .03 : 1e-6;
  const x = sorted(q.answer ?? []), y = sorted(b[i].answer ?? []), wrong = x.findIndex((r, k) => !y[k] || !r.every((v, j) => close(v, y[k][j], room)));
  const same = x.length === y.length && wrong < 0; if (!same) bad++;
  console.log(`${same ? 'same     ' : 'DIFFERENT'} ${q.name} (${x.length} and ${y.length} rows)${same ? '' : '  ' + JSON.stringify([x[wrong], y[wrong]])}`);
}
console.log(bad ? `${bad} answers differ` : 'All answers are the same.'); process.exit(bad ? 1 : 0);
