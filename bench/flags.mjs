// PostHog's server SDK decides 2,000 people by itself, from the definitions it gets here. Bloodstat has to say the same for each
// of them and for every kind of condition: node bench/flags.mjs ./bloodstat
import { createRequire } from 'node:module'; import { spawn } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const need = createRequire(new URL('../tools/package.json', import.meta.url)), { PostHog } = need('posthog-node');
const port = +(process.env.PORT ?? 7876), home = `http://localhost:${port}`, dir = fs.mkdtempSync(path.join(os.tmpdir(), 'flags-')), wait = ms => new Promise(r => setTimeout(r, ms));
const server = spawn(process.argv[2], ['--data', dir + '/d', '--port', String(port)], { env: { ...process.env, BLOODSTAT_KEY: 'k' }, stdio: 'ignore' }); while (!await fetch(home + '/_health').then(r => r.ok, () => false)) await wait(50);
const api = async (p, body, method = body ? 'POST' : 'GET') => { const r = await fetch(home + '/api/projects/1/' + p, { method, body: body && JSON.stringify(body), headers: { Authorization: 'Bearer k' } }); const t = await r.text(); try { return JSON.parse(t); } catch { return { status: r.status, t }; } };
const token = JSON.parse(fs.readFileSync(dir + '/d/settings.json')).token;
const person = (key, operator, value) => ({ key, operator, value, type: 'person' });
const cohort = await api('cohorts/', { name: 'Payers', filters: { properties: { type: 'OR', values: [{ type: 'AND', values: [person('plan', 'exact', ['pro', 'team']), person('n', 'gt', 3)] }] } } });
const flags = {
  'all-on': { groups: [{ properties: [], rollout_percentage: 100 }] }, 'nobody': { groups: [{ properties: [], rollout_percentage: 0 }] }, 'some-37': { groups: [{ properties: [], rollout_percentage: 37 }] },
  'three-ways': { groups: [{ properties: [], rollout_percentage: 80 }], multivariate: { variants: [{ key: 'control', rollout_percentage: 33.3 }, { key: 'red', rollout_percentage: 33.3 }, { key: 'blood', rollout_percentage: 33.4 }] }, payloads: { red: '{"color":"red"}', blood: '"deep"' } },
  'named-variant': { groups: [{ properties: [], rollout_percentage: 50 }, { properties: [person('plan', 'exact', 'pro')], rollout_percentage: 100, variant: 'b' }], multivariate: { variants: [{ key: 'a', rollout_percentage: 50 }, { key: 'b', rollout_percentage: 50 }] } },
  'payers': { groups: [{ properties: [{ key: 'id', type: 'cohort', value: cohort.id, operator: 'in' }], rollout_percentage: 100 }] }, 'not-payers': { groups: [{ properties: [{ key: 'id', type: 'cohort', value: cohort.id, operator: 'not_in' }], rollout_percentage: 60 }] },
};
for (const [op, v] of [['exact', 'PRO'], ['is_not', ['pro', 'free']], ['icontains', 'RE'], ['not_icontains', 'e'], ['regex', '^p.o$'], ['not_regex', '^p'], ['is_set', 'is_set']]) flags['plan-' + op] = { groups: [{ properties: [person('plan', op, v)], rollout_percentage: 100 }] };
for (const op of ['gt', 'gte', 'lt', 'lte', 'exact']) flags['n-' + op] = { groups: [{ properties: [person('n', op, op === 'exact' ? '4' : 4)], rollout_percentage: 100 }] };
for (const op of ['is_date_before', 'is_date_after']) flags['since-' + op] = { groups: [{ properties: [person('since', op, '2026-06-01')], rollout_percentage: 100 }] };
await fetch(home + '/batch/', { method: 'POST', body: JSON.stringify({ api_key: token, batch: [{ event: '$groupidentify', distinct_id: 'x', properties: { $group_type: 'company', $group_key: 'c1', $group_set: { size: 10 } } }] }) }); await api('groups_types/');
flags['company-50'] = { aggregation_group_type_index: 0, groups: [{ properties: [], rollout_percentage: 50 }], multivariate: { variants: [{ key: 'x', rollout_percentage: 50 }, { key: 'y', rollout_percentage: 50 }] } };
flags['company-big'] = { aggregation_group_type_index: 0, groups: [{ properties: [{ key: 'size', type: 'group', group_type_index: 0, operator: 'gt', value: 5 }], rollout_percentage: 100 }] };
flags['early'] = { early_exit: true, groups: [{ properties: [person('plan', 'exact', 'pro')], rollout_percentage: 30 }, { properties: [], rollout_percentage: 100 }] };
for (const [key, filters] of Object.entries(flags)) { const r = await api('feature_flags/', { key, name: '', filters }); if (!r.id) console.log('NOT MADE', key, r); }
const node = new PostHog(token, { host: home, personalApiKey: 'k', featureFlagsPollingInterval: 1e6 }); node.on('error', e => console.log('error', String(e))); await node.reloadFeatureFlags();
let same = 0, bad = []; const plans = ['pro', 'free', 'team', 'Premium', ''], started = Date.now();
await Promise.all(Array.from({ length: 8 }, async (_, w) => { for (let i = w; i < 2000; i += 8) {
  const id = `person_${i}`, props = { plan: plans[i % 5], n: i % 9, since: `2026-${String(i % 12 + 1).padStart(2, '0')}-10` };
  const mine = await (await fetch(home + '/flags/?v=2', { method: 'POST', body: JSON.stringify({ token, distinct_id: id, person_properties: props, groups: { company: 'c' + i % 40 }, group_properties: { company: { size: i % 11 } } }) })).json();
  const theirs = await node.getAllFlags(id, { personProperties: Object.fromEntries(Object.entries(props).map(([k, v]) => [k, String(v)])), onlyEvaluateLocally: true, groups: { company: 'c' + i % 40 }, groupProperties: { company: { size: String(i % 11) } } });
  for (const key of Object.keys(flags)) { const f = mine.flags[key], a = f.enabled ? f.variant ?? true : false, b = theirs[key] ?? '?'; if (a === b) same++; else bad.push([key, id, a, b, JSON.stringify(props)]); }
} }));
console.log(`${same} the same, ${bad.length} different, in ${Date.now() - started} ms`); for (const b of bad.slice(0, 12)) console.log('FAIL ' + b.join(' | '));
const payload = await node.getFeatureFlagPayload('three-ways', 'person_1', 'red'); if (payload?.color !== 'red') bad.push(['payload', payload]);
await node.shutdown(); server.kill(); await wait(300); fs.rmSync(dir, { recursive: true }); process.exit(bad.length ? 1 : 0);
