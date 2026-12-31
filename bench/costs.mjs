// The same calls to AI models through PostHog's own code and through Bloodstat, which has to come to the same costs for each of
// them: node bench/costs.mjs ./bloodstat
import { createRequire } from 'node:module'; import { spawn } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const need = createRequire(new URL('../tools/package.json', import.meta.url)), { build } = need('esbuild'), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'costs-')), port = +(process.env.PORT ?? 7878);
// PostHog's code, at the version in tools/package.json.
const files = ['index', 'cost-model-matching', 'cost-utils', 'input-costs', 'long-context', 'modality-tokens', 'output-costs', 'provider-matching', 'request-costs', 'web-search-costs', 'providers/index', 'providers/canonical-providers', 'providers/manual-providers', 'providers/types'].map(f => f + '.ts').concat('providers/llm-costs.json');
fs.mkdirSync(dir + '/providers');
await Promise.all(files.map(async f => { const r = await fetch(`https://raw.githubusercontent.com/PostHog/posthog/${need('./package.json').posthog}/nodejs/src/ingestion/pipelines/ai/costs/${f}`); if (r.ok) fs.writeFileSync(`${dir}/${f}`, Buffer.from(await r.arrayBuffer())); else console.log('not there', f); }));
// What it says to the rest of PostHog goes nowhere.
const quiet = { name: 'quiet', setup(b) {
  b.onResolve({ filter: /^~\// }, a => ({ path: a.path, namespace: 'quiet' })); b.onResolve({ filter: /^js-big-decimal$/ }, () => ({ path: need.resolve('js-big-decimal') }));
  b.onLoad({ filter: /.*/, namespace: 'quiet' }, a => ({ loader: 'js', contents: a.path.endsWith('metrics') ? 'const c = { labels: () => c, inc() {} }; export const aiCostLookupCounter = c, aiCostModalityExtractionCounter = c, aiCostTotalOutcomeCounter = c, aiCacheExclusiveFallbackCounter = c, aiCostModalityCounter = c;' : a.path.endsWith('logger') ? 'export const logger = { warn() {}, error() {}, info() {}, debug() {} };' : 'export {};' }));
} };
await build({ entryPoints: [dir + '/index.ts'], bundle: true, format: 'esm', platform: 'node', outfile: dir + '/theirs.mjs', plugins: [quiet], logLevel: 'error' });
const { processCost } = await import(dir + '/theirs.mjs');

let seed = +(process.env.SEED ?? 5); const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647, pick = a => a[Math.floor(rnd() * a.length)], some = p => rnd() < p;
const listed = JSON.parse(fs.readFileSync(dir + '/providers/llm-costs.json')).filter(r => r.cost.default).map(r => r.model);
const other = ['gpt-4', 'gpt-5.1-2026-01-01', 'claude-opus-5-20260101', 'Claude-Opus-5.5', 'anthropic.claude-sonnet-5-v1:0', 'models/gemini-3-flash-preview', 'gemini-2.5-pro', 'gemini-2.5-pro-preview-05-06', 'my-own-model', 'text-embedding-3-small', 'openai/text-embedding-3-large', 'mistral-large-latest', 'claude-opus-5@20260101', 'us.anthropic.claude-opus-5-v1:0', 'arn:aws:bedrock:eu-west-1:123456789012:inference-profile/eu.anthropic.claude-sonnet-5-v1:0', 'gpt 5.1', 'o3', 'llama-3.3-70b-versatile', 'deepseek-chat', 'grok-4', '', '/', 'é'];
const providers = ['openai', 'anthropic', 'gemini', 'vertex', 'gateway', 'mistral', 'azure', 'bedrock', 'openrouter', 'groq', 'Together', 'deepinfra', 'x-ai', 'or', 'google', 'a', 'fireworks-ai', '-'], events = [];
for (let i = 0; i < 12000; i++) {
  const model = some(.6) ? pick(listed) : pick(other), n = m => Math.floor(rnd() * m), p = { $ai_model: some(.3) && model.includes('/') ? model.split('/').pop() : model };
  if (some(.7)) p.$ai_provider = pick(providers); if (some(.1)) p.$ai_framework = 'vercel'; if (some(.1)) p.$ai_service_tier = pick(['flex', 'priority', 'default']); if (some(.05)) p.$ai_web_search_count = n(5); if (some(.02)) p.$ai_request_count = 2;
  if (some(.95)) p.$ai_input_tokens = some(.1) ? n(900000) : n(20000); if (some(.95)) p.$ai_output_tokens = n(5000); if (some(.4)) p.$ai_cache_read_input_tokens = n(15000); if (some(.3)) p.$ai_cache_creation_input_tokens = n(8000);
  if (some(.1)) { p.$ai_cache_creation_5m_input_tokens = n(4000); p.$ai_cache_creation_1h_input_tokens = n(4000); } if (some(.2)) p.$ai_reasoning_tokens = n(3000); if (some(.05)) p.$ai_cache_reporting_exclusive = some(.5);
  if (some(.05)) p.$ai_input_cost_usd = .01; if (some(.05)) p.$ai_output_cost_usd = .02; if (some(.02)) p.$ai_request_cost_usd = .003; if (some(.03)) { p.$ai_total_cost_usd = 1.5; if (some(.5)) p.$ai_cost_passthrough = true; }
  if (some(.05)) { p.$ai_input_token_price = .000003; p.$ai_output_token_price = .000015; if (some(.5)) p.$ai_cache_read_token_price = 3e-7; if (some(.5)) p.$ai_cache_write_token_price = 4e-6; if (some(.2)) p.$ai_request_price = .01; }
  events.push({ uuid: '01a1c93b-9888-731f-8b27-' + i.toString(16).padStart(12, '0'), event: some(.9) ? '$ai_generation' : '$ai_embedding', distinct_id: 'x' + i % 50, properties: p });
}

const server = spawn(process.argv[2], ['--data', dir + '/d', '--port', String(port)], { env: { ...process.env, BLOODSTAT_KEY: 'k' }, stdio: 'ignore' }), home = `http://localhost:${port}`; while (!await fetch(home + '/_health').then(r => r.ok, () => false)) await new Promise(r => setTimeout(r, 50));
const token = JSON.parse(fs.readFileSync(dir + '/d/settings.json')).token, started = Date.now();
for (let i = 0; i < events.length; i += 500) { const r = await fetch(home + '/batch/', { method: 'POST', body: JSON.stringify({ api_key: token, batch: events.slice(i, i + 500) }) }); if (r.status !== 200) console.log('refused', r.status, await r.text()); }
const ms = Date.now() - started, money = ['input', 'output', 'request', 'web_search', 'total'].map(k => `$ai_${k}_cost_usd`), names = ['$ai_model_cost_used', '$ai_cost_model_provider'];
const answer = await (await fetch(home + '/api/projects/1/query/', { method: 'POST', headers: { Authorization: 'Bearer k' }, body: JSON.stringify({ query: `SELECT uuid, ${[...money, ...names].map(k => 'properties.' + k).join(', ')} FROM events LIMIT 100000` }) })).json();
const ours = new Map(answer.results.map(r => [r[0], r.slice(1)])), bad = []; let same = 0;
for (const e of events) {
  const want = processCost({ event: e.event, properties: structuredClone(e.properties) }).properties, got = ours.get(e.uuid) ?? [];
  // PostHog writes down that a call cost nothing extra, and Bloodstat leaves that out.
  const fine = money.every((k, i) => { const a = want[k] ?? null, b = got[i] ?? null; return a === null || b === null ? (a ?? 0) === (b ?? 0) && (a === b || i === 2 || i === 3) : Math.abs(a - b) <= 1e-9 + Math.abs(a) * 1e-6; }) && names.every((k, i) => (want[k] ?? null) === (got[5 + i] ?? null));
  if (fine) same++; else bad.push([JSON.stringify(e.properties), [...money, ...names].map(k => want[k]).join(' '), got.join(' ')].join('\n    '));
}
console.log(`${same} of ${events.length} calls cost the same, taken in within ${ms} ms`); for (const b of bad.slice(0, 5)) console.log('  ' + b);
server.kill(); fs.rmSync(dir, { recursive: true }); process.exit(bad.length ? 1 : 0);
