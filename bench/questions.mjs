// Asks a server ten questions through PostHog's query API and says how long the answers took.
// It works for Bloodstat and for PostHog, because both answer POST /api/projects/ID/query/.
//
//   node bench/questions.mjs http://localhost:7777 KEY [project] [times]
const [,, base, key, project = '1', times = '15', out] = process.argv;
// A whole day, so that both servers are asked about the same time.
const month = new Date(Date.now() - 30 * 864e5).toISOString().slice(0, 10);
export const questions = [
  ['Events by name', "SELECT event, count() FROM events GROUP BY event ORDER BY count() DESC"],
  ['Page views per day', "SELECT toStartOfDay(timestamp) AS day, count() FROM events WHERE event = '$pageview' GROUP BY day ORDER BY day"],
  ['Visitors per day', "SELECT toStartOfDay(timestamp) AS day, count(DISTINCT person_id) FROM events WHERE event = '$pageview' GROUP BY day ORDER BY day"],
  ['Visitors in 30 days', `SELECT count(DISTINCT person_id) FROM events WHERE timestamp >= toDateTime('${month} 00:00:00')`],
  ['Top pages', "SELECT properties.$pathname AS page, count() AS views, count(DISTINCT person_id) AS visitors FROM events WHERE event = '$pageview' GROUP BY page ORDER BY views DESC LIMIT 10"],
  ['Top sources', "SELECT properties.$referring_domain AS source, count(DISTINCT person_id) AS visitors FROM events GROUP BY source ORDER BY visitors DESC LIMIT 10"],
  ['Browsers per week', "SELECT toStartOfWeek(timestamp) AS week, properties.$browser AS browser, count() FROM events GROUP BY week, browser ORDER BY week, browser"],
  ['Revenue per day', "SELECT toStartOfDay(timestamp) AS day, sum(toFloat(properties.amount)) FROM events WHERE event = 'order paid' GROUP BY day ORDER BY day"],
  ['Page speed, 75th percentile', "SELECT quantile(0.75)(toFloat(properties.$web_vitals_LCP_value)) FROM events WHERE event = '$web_vitals'"],
  ['Newest events', "SELECT timestamp, event, distinct_id FROM events ORDER BY timestamp DESC LIMIT 100"],
];
const ask = async query => {
  const t = performance.now();
  const r = await fetch(`${base}/api/projects/${project}/query/`, { method: 'POST', headers: { authorization: 'Bearer ' + key, 'content-type': 'application/json' }, body: JSON.stringify({ query: { kind: 'HogQLQuery', query }, refresh: 'force_blocking' }) });
  const text = await r.text(), ms = performance.now() - t;
  if (!r.ok) throw new Error(r.status + ' ' + text.slice(0, 300));
  return { ms, answer: JSON.parse(text) };
};
const median = xs => { const s = [...xs].sort((a, b) => a - b); return s[s.length >> 1]; };
const results = [];
for (const [name, sql] of questions) {
  try {
    const first = await ask(sql), runs = [];
    // Slow answers are asked for fewer times.
    const n = first.ms > 5000 ? 3 : first.ms > 1000 ? 5 : +times;
    for (let i = 0; i < n; i++) runs.push((await ask(sql)).ms);
    const rows = first.answer.results;
    results.push({ name, first: +first.ms.toFixed(2), median: +median(runs).toFixed(2), best: +Math.min(...runs).toFixed(2), rows: rows.length, answer: rows });
    console.log(`${median(runs).toFixed(1).padStart(9)} ms  ${name}   (first ${first.ms.toFixed(0)}, best ${Math.min(...runs).toFixed(1)}, ${rows.length} rows, ${JSON.stringify(rows[0]).slice(0, 90)})`);
  } catch (e) { results.push({ name, error: String(e) }); console.log(`   failed    ${name}: ${e}`); }
}
const ok = results.filter(r => r.median);
console.log(`${ok.reduce((a, r) => a + r.median, 0).toFixed(1).padStart(9)} ms  all ${ok.length} together`);
if (out) (await import('node:fs')).writeFileSync(out, JSON.stringify(results, null, 1));
