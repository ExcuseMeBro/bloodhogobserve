// Checks the table in the README: PostHog's own SDKs do everything in it against a fresh Bloodstat, and PostHog's API
// addresses have to give it back. Needs Chrome, and `npm install` in tools/.
//
//   node bench/parity.mjs ./bloodstat
import { createRequire } from 'node:module'; import { execFileSync, spawn } from 'node:child_process';
import fs from 'node:fs'; import http from 'node:http'; import os from 'node:os'; import path from 'node:path';

const need = createRequire(new URL('../tools/package.json', import.meta.url));
const { chromium } = need('playwright-core'), { build } = need('esbuild'), { PostHog } = need('posthog-node');
const version = name => JSON.parse(fs.readFileSync(new URL(`../tools/node_modules/${name}/package.json`, import.meta.url))).version;
const port = +(process.env.PORT ?? 7875), home = `http://localhost:${port}`, key = 'key_parity', folder = fs.mkdtempSync(path.join(os.tmpdir(), 'parity-'));
const server = spawn(process.argv[2] ?? './bloodstat', ['--data', folder + '/data', '--port', String(port)], { env: { ...process.env, BLOODSTAT_KEY: key }, stdio: 'ignore' });
const wait = ms => new Promise(r => setTimeout(r, ms));
for (let i = 0; i < 200; i++) try { await fetch(home + '/health'); break; } catch { await wait(50); }

const api = async (where, body, method = body ? 'POST' : 'GET', auth = key) => {
  const r = await fetch(home + (where.startsWith('/') ? where : '/api/projects/1/' + where), { method, body: body && JSON.stringify(body), headers: auth ? { Authorization: 'Bearer ' + auth } : {} });
  const text = await r.text(); try { return Object.assign(JSON.parse(text), { status: r.status }); } catch { return { status: r.status, text }; }
};
const sql = async q => (await api('query/', { query: { kind: 'HogQLQuery', query: q } })).results;
const one = async q => (await sql(q))[0][0];
const { api_token: token } = await api('/api/projects/1/');

// ---- A website with posthog-js, set up like the README says ----
const script = (await build({
  stdin: { resolveDir: new URL('../tools', import.meta.url).pathname, contents: `import posthog from 'posthog-js';
    posthog.init('${token}', { api_host: '${home}', defaults: '2025-11-30', opt_out_useragent_filter: true }); window.posthog = posthog;` },
  bundle: true, write: false, format: 'iife',
})).outputFiles[0].text;
// ---- Two releases of a small till, made small by esbuild, with their source maps sent by PostHog's own tools ----
const till = n => `${'// Release 2\n'.repeat(n - 1)}export class Till {
  addOrder(order: { id: number, lines: string[] }) {
    return this.priceOf(order) * ${n};
  }
  priceOf(order: { id: number, lines: string[] }) {
    if (order.lines.length === 0) throw new TypeError(\`Order \${order.id} is empty\`);
    return order.lines.length * 7;
  }
}
${n > 1 ? 'export const change = (paid: number, due: number) => { console.log(paid); return paid - due; };\n' : ''}`;
// Both tools tell PostHog how they are used, and only one lets you turn that off. What isn't for this server goes nowhere.
const dead = 'http://127.0.0.1:9', cli = (name, ...args) => execFileSync(process.execPath, [path.join(path.dirname(need.resolve(name + '/package.json')), need(name + '/package.json').bin[name === 'hog' ? 'hog' : 'posthog-cli']), ...args], { cwd: folder, stdio: 'pipe', env: {
  ...process.env, HOME: folder, HTTPS_PROXY: dead, https_proxy: dead, NO_PROXY: 'localhost', no_proxy: 'localhost', DO_NOT_TRACK: '1', HOG_NO_UPDATE_CHECK: '1',
  POSTHOG_CLI_HOST: home, POSTHOG_CLI_API_KEY: 'phx_' + key, POSTHOG_CLI_PROJECT_ID: '1', HOG_HOST: home, HOG_PERSONAL_API_KEY: 'phx_' + key, HOG_PROJECT_ID: '1' } }).toString();
let uploaded = ''; for (const n of [1, 2]) {
  fs.mkdirSync(`${folder}/src${n}/src`, { recursive: true }); fs.writeFileSync(`${folder}/src${n}/src/till.ts`, till(n));
  fs.writeFileSync(`${folder}/src${n}/src/main.ts`, `import { Till${n > 1 ? ', change' : ''} } from './till';\n${n > 1 ? 'change(10, 7);\n' : ''}const till = new Till();\nsetTimeout(() => { till.addOrder({ id: 40 + ${n}, lines: [] }); }, 300);\n`);
  await build({ entryPoints: ['src/main.ts'], absWorkingDir: `${folder}/src${n}`, bundle: true, minify: true, sourcemap: true, outfile: `${folder}/src${n}/dist/till.js` });
  try {
    if (n === 1) for (const what of ['inject', 'upload']) cli('@posthog/cli', 'sourcemap', what, '--directory', `src${n}/dist`, '--release-name', 'till', '--release-version', '1');
    else cli('hog', 'error-tracking', 'process', `src${n}/dist`, '--kind', 'js', '--release-name', 'till', '--release-version', '2');
  } catch (e) { uploaded += `${e.message} ${e.stdout} ${e.stderr}`; }
}
const site = http.createServer((q, r) => {
  if (q.url === '/app.js') { r.setHeader('content-type', 'text/javascript'); return r.end(script); }
  if (q.url.endsWith('/till.js')) { r.setHeader('content-type', 'text/javascript'); return r.end(fs.readFileSync(`${folder}/src${q.url[1]}/dist/till.js`)); }
  r.setHeader('content-type', 'text/html; charset=utf-8');
  if (q.headers.host.startsWith('elsewhere')) return r.end('Another website');
  r.end(`<!doctype html><title>Shop</title><h1>Garlic</h1><button id="buy">Buy garlic</button> <a id="next" href="/next">Next</a> <a id="away" href="http://elsewhere.localhost:${site.address().port}/">Elsewhere</a> <button id="dead">Broken</button>
    <form id="order" onsubmit="event.preventDefault()"><select name="size" id="size"><option>small</option><option>large</option></select><input name="village" id="village"><button id="send">Order</button></form><script src="/app.js"></script>${q.url.startsWith('/till') ? `<script src="/${q.url[5]}/till.js"></script>` : ''}`);
}).listen(0); await new Promise(r => site.once('listening', r));
const shop = `http://localhost:${site.address().port}`;

const browser = await chromium.launch({ channel: 'chrome' }), tab = await browser.newPage(), noise = [];
tab.on('response', r => { if (r.url().startsWith(home) && r.status() >= 400) noise.push(r.status() + ' ' + r.url()); });
await tab.goto(shop + '/?utm_source=letter'); await wait(1200);
await tab.click('#buy'); await tab.selectOption('#size', 'large'); await tab.click('#send');
for (let i = 0; i < 4; i++) await tab.click('#dead', { delay: 5 });
await tab.evaluate(() => {
  history.pushState({}, '', '/cart');
  console.log('basket', { garlic: 3 }); console.error('no more garlic');
  posthog.capture('order paid', { amount: 12.5, basket: { size: 'large' } });
  posthog.identify('ada', { plan: 'castle' }, { came_from: 'a letter' }); posthog.alias('ada-by-phone');
  posthog.setPersonProperties({ village: 'Whitby' }); posthog.group('company', 'acme', { seats: 7 });
  posthog.capture('invoice opened');
  posthog.captureException(new RangeError('too much garlic'));
  setTimeout(() => { throw new TypeError('no mirror'); }); Promise.reject(new Error('no answer'));
});
await wait(3500);
await tab.click('#next'); await wait(700);
for (const n of [1, 2]) { await tab.goto(shop + '/till' + n); await wait(900); }
await tab.click('#away'); await wait(700); await browser.close();

// ---- A server with posthog-node ----
const node = new PostHog(token, { host: home, personalApiKey: key }), wrong = []; node.on('error', e => wrong.push(e));
node.capture({ distinctId: 'renfield', event: 'fly eaten', properties: { flies: 2 }, groups: { company: 'acme' } });
node.identify({ distinctId: 'renfield', properties: { ward: 'B' } }); node.alias({ distinctId: 'renfield', alias: 'patient-7' });
node.groupIdentify({ groupType: 'company', groupKey: 'acme', properties: { city: 'Hoorn' } });
node.captureException(new Error('spider not found'), { distinctId: 'renfield' });
node.capture({ distinctId: 'renfield', event: '$ai_generation', properties: { $ai_model: 'opus', $ai_input_tokens: 900, $ai_output_tokens: 40, $ai_total_cost_usd: 0.02 } });
const flags = await node.getAllFlags('renfield'); await node.shutdown(); await wait(300);

// ---- What came of it, by PostHog's own addresses ----
let failed = 0;
const row = async (name, check) => {
  let ok = false, why = ''; try { ok = await check(); } catch (e) { why = String(e); }
  if (ok !== true) { failed++; why ||= JSON.stringify(ok)?.slice(0, 300); }
  console.log(`${ok === true ? 'ok  ' : 'FAIL'} ${name}${ok === true ? '' : '   ' + why}`);
};
const kinds = async (kind, more = '') => await one(`SELECT count() FROM events WHERE event = '$autocapture' AND properties.$event_type = '${kind}' ${more}`) > 0;
const person = async id => (await api('persons/?distinct_id=' + id)).results[0];
const issues = async () => (await api('error_tracking/issues/')).results.map(i => i.name + ': ' + i.description);
const recording = (await api('session_recordings/')).results?.[0], frames = recording ? (await api(`session_recordings/${recording.id}/snapshots/?source=blob_v2&blob_key=0`)).text.trim().split('\n').map(l => JSON.parse(l)[1]) : [];

console.log(`posthog-js ${version('posthog-js')}, posthog-node ${version('posthog-node')}, @posthog/cli ${version('@posthog/cli')} and hog ${version('hog')}\n`);
await row('Custom events', async () => JSON.stringify(await sql("SELECT properties.amount, properties.basket.size FROM events WHERE event = 'order paid'")) === '[[12.5,"large"]]');
await row('Pageviews', async () => JSON.stringify(await sql("SELECT properties.$pathname FROM events WHERE event = '$pageview' ORDER BY timestamp LIMIT 3")) === '[["/"],["/cart"],["/next"]]' && await one("SELECT count() FROM events WHERE event = '$pageleave'") > 0);
await row('Autocapture: clicks', () => kinds('click', "AND properties.$el_text = 'Buy garlic'"));
await row('Autocapture: link clicks', async () => await kinds('click', "AND properties.$elements_chain LIKE '%href=\"/next\"%'") && await kinds('click', "AND properties.$external_click_url LIKE '%elsewhere%'"));
await row('Autocapture: input changes', () => kinds('change'));
await row('Autocapture: form submits', () => kinds('submit'));
await row('Autocapture: rage clicks', async () => await one("SELECT count() FROM events WHERE event = '$rageclick'") > 0);
await row('Identifying people', async () => { const p = await person('ada'); return p.distinct_ids.length === 3 && p.distinct_ids.includes('ada') && await one("SELECT uniq(person_id) FROM events WHERE properties.$lib = 'web'") === 1 || p; });
await row('Aliases', async () => (await person('ada')).id === (await person('ada-by-phone')).id && (await person('renfield')).id === (await person('patient-7')).id);
await row('Person profiles', async () => { const p = (await person('ada')).properties; return p.plan === 'castle' && p.came_from === 'a letter' && p.village === 'Whitby' && (await person('renfield')).properties.ward === 'B' || p; });
await row('Groups', async () => JSON.stringify(await sql("SELECT event FROM events WHERE properties.$groups.company = 'acme' AND event IN ('invoice opened', 'fly eaten') ORDER BY event")) === '[["fly eaten"],["invoice opened"]]');
await row('Session replay', async () => frames.some(f => f.type === 2) && frames.some(f => f.type === 3) && recording.click_count > 0 || recording);
await row('Console logs in replays', async () => frames.some(f => f.type === 6 && f.data.plugin === 'rrweb/console@1' && JSON.stringify(f).includes('no more garlic')));
await row('Error tracking', async () => { const all = await issues(); return all.includes('RangeError: too much garlic') && all.includes('Error: spider not found') || all; });
await row('Exception autocapture', async () => { const all = await issues(); return all.includes('TypeError: no mirror') && all.includes('Error: no answer') || all; });
await row('Source maps', async () => {
  if (uploaded) return uploaded;
  const errors = (await api('events/?event=$exception&limit=100')).results.map(e => e.properties.$exception_list[0]).filter(e => /^Order 4\d is empty$/.test(e.value));
  const stacks = errors.map(e => e.stacktrace.frames.map(f => [f.resolved, f.source.split('/').slice(-2).join('/'), f.line, f.resolved_name, f.context.line.line.trim().slice(0, 30)].join(' ')).reverse().slice(0, 2).join(', ')).sort();
  const mine = (await api('error_tracking/issues/')).results.filter(i => i.description.startsWith('Order 4'));
  return stacks.length === 2 && stacks[0] === 'true src/till.ts 6 Till.priceOf if (order.lines.length === 0) , true src/till.ts 3 Till.addOrder return this.priceOf(order) * 1' && stacks[1] === 'true src/till.ts 7 Till.priceOf if (order.lines.length === 0) , true src/till.ts 4 Till.addOrder return this.priceOf(order) * 2'
    && errors[0].stacktrace.frames.some(f => f.function !== f.resolved_name) && mine.length === 1 && mine[0].occurrences === 2 || { stacks, mine };
});
await row('AI events', async () => await one("SELECT sum(toFloat(properties.$ai_total_cost_usd)) FROM events WHERE event = '$ai_generation'") === 0.02);
await row('Web vitals', async () => await one("SELECT count() FROM events WHERE event = '$web_vitals'") > 0);
await row('HogQL on events', async () => (await sql("SELECT person.properties.plan, count() AS n FROM events WHERE properties.$browser = 'Chrome' AND timestamp > now() - INTERVAL 1 DAY GROUP BY 1 ORDER BY n DESC"))[0][0] === 'castle');
await row('HogQL on sessions', async () => { const [[id, pages, first]] = await sql('SELECT session_id, $pageview_count, $entry_pathname FROM sessions ORDER BY $pageview_count DESC LIMIT 1'); return id === recording.id && pages >= 3 && first === '/'; });
await row('Dashboards', async () => {
  const { id } = await api('insights/', { name: 'Flies per patient', query: { kind: 'HogQLQuery', query: "SELECT distinct_id, sum(properties.flies) FROM events WHERE event = 'fly eaten' GROUP BY 1" } });
  const cookie = (await fetch(`${home}/login?key=${key}`, { redirect: 'manual' })).headers.get('set-cookie').split(';')[0], page = await (await fetch(home, { headers: { cookie } })).text();
  await api(`insights/${id}/`, undefined, 'DELETE'); return page.includes('Flies per patient') && page.includes('renfield');
});
await row('Query API', async () => { const r = await api('query/', { query: { kind: 'HogQLQuery', query: 'SELECT count() FROM events WHERE event = {e}', values: { e: 'order paid' } } }); return r.results[0][0] === 1 && r.columns[0] === 'count()' && r.types.length === 1; });
await row('Events API', async () => { const r = await api('events/?event=order+paid'), e = r.results[0]; return r.next === null && e.distinct_id.length > 0 && (await api(`events/${e.id}/`)).properties.amount === 12.5; });
await row('Persons API', async () => { const r = await api('persons/?search=ada'); return r.count === 1 && (await api(`persons/${r.results[0].uuid}/`)).properties.plan === 'castle'; });
await row('Groups API', async () => { const g = await api('groups/find?group_type_index=0&group_key=acme'); return g.group_properties.seats === 7 && g.group_properties.city === 'Hoorn' || g; });
await row('Error tracking API', async () => { const i = (await api('error_tracking/issues/')).results[0]; return (await api(`error_tracking/issues/${i.id}/`, { status: 'resolved' }, 'PATCH')).status === 200 && (await api(`error_tracking/issues/${i.id}/`)).id === i.id; });
await row('Session recordings API', async () => recording.distinct_id.length > 0 && (await api(`session_recordings/${recording.id}/`)).id === recording.id && (await api('session_recordings/?distinct_ids=["nobody"]')).results.length === 0);
await row('Dashboards and insights API', async () => {
  const made = await api('insights/', { name: 'Orders', query: { kind: 'DataVisualizationNode', display: 'BoldNumber', source: { kind: 'HogQLQuery', query: "SELECT count() FROM events WHERE event = 'order paid'" } } });
  const board = await api(`dashboards/${(await api('dashboards/')).results[0].id}/`);
  return made.result[0][0] === 1 && board.tiles[0].insight.name === 'Orders' && (await api(`insights/${made.id}/`, { deleted: true }, 'PATCH')).status === 200 && (await api('insights/')).count === 0;
});
await row('Personal API keys', async () => (await api('events/', undefined, 'GET', null)).status === 401 && (await api('events/', undefined, 'GET', 'phx_wrong')).status === 401 && (await api(`events/?personal_api_key=${key}`, undefined, 'GET', null)).status === 200);
await row('Agent tools (MCP)', async () => {
  const call = (method, params) => api('/mcp', { jsonrpc: '2.0', id: 1, method, params });
  const tools = (await call('tools/list', {})).result.tools.map(t => t.name), r = await call('tools/call', { name: 'sql', arguments: { query: "SELECT count() AS paid FROM events WHERE event = 'order paid'" } });
  return tools.includes('sql') && r.result.isError === false && /\b1\b/.test(r.result.content[0].text) || r;
});
await row('Apps that ask for flags get none, and no errors', async () => Object.keys(flags).length === 0 && wrong.length === 0 && noise.length === 0 || { flags, wrong: wrong.map(String), noise });

server.kill(); site.close(); await wait(300); fs.rmSync(folder, { recursive: true, force: true });
console.log(failed ? `\n${failed} went wrong.` : '\nAll as in the README.'); process.exit(failed ? 1 : 0);
