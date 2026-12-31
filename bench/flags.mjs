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
for (const op of ['is_date_before', 'is_date_after']) for (const [i, v] of ['2026-06-01', '-100d', '7m', '-1y', '2026-05-10T00:00:00Z'].entries()) flags[`since-${op}-${i}`] = { groups: [{ properties: [person('since', op, v)], rollout_percentage: 100 }] };
for (const [i, [op, v]] of [['starts_with', 'PR'], ['not_starts_with', 'pr'], ['ends_with', 'EE'], ['not_ends_with', 'm'], ['exact', []], ['is_not', ['']], ['regex', '^(pro|team)$'], ['regex', '(['], ['not_regex', '(['], ['regex', '^(?!pro).+$']].entries()) flags[`more-${op}-${i}`] = { groups: [{ properties: [person('plan', op, v)], rollout_percentage: 100 }] };
// True and false, large and small letters, and versions.
for (const [i, [op, v]] of [['exact', true], ['exact', 'true'], ['exact', ['true']], ['exact', 'false'], ['is_not', 'TRUE'], ['is_not', false]].entries()) for (const key of ['vip', 'plan']) flags[`${key}-yes-${i}`] = { groups: [{ properties: [person(key, op, v)], rollout_percentage: 100 }] };
for (const [i, [op, v]] of [['exact', 'MÜNCHEN'], ['is_not', ['łódź', 'hoorn']], ['icontains', 'ün'], ['icontains', 'NCH'], ['starts_with', 'Łó']].entries()) flags['city-' + i] = { groups: [{ properties: [person('city', op, v)], rollout_percentage: 100 }] };
for (const op of ['eq', 'neq', 'gt', 'gte', 'lt', 'lte', 'tilde', 'caret']) for (const v of ['1.2.3', 'v0.4', '0.0.2']) flags[`version-${op}-${v.replaceAll('.', '_')}`] = { groups: [{ properties: [person('version', 'semver_' + op, v)], rollout_percentage: 100 }] };
for (const v of ['1.*', '1.2.*']) flags['version-star-' + v.length] = { groups: [{ properties: [person('version', 'semver_wildcard', v)], rollout_percentage: 100 }] };
flags['kept-out'] = { holdout: { id: 7, exclusion_percentage: 20 }, groups: [{ properties: [], rollout_percentage: 60 }], multivariate: { variants: [{ key: 'a', rollout_percentage: 50 }, { key: 'b', rollout_percentage: 50 }] } };
// One that only the server can decide: an SDK leaves such a pattern to it.
const hard = new Set(['more-regex-9']);
flags['three-steps'] = { groups: [{ properties: [{ key: 'two-steps', type: 'flag', operator: 'flag_evaluates_to', value: true }, person('plan', 'is_not', 'team')], rollout_percentage: 100 }] };
flags['not-red'] = { groups: [{ properties: [{ key: 'three-ways', type: 'flag', operator: 'flag_evaluates_to', value: false }], rollout_percentage: 100 }] };
flags['two-steps'] = { groups: [{ properties: [{ key: 'three-ways', type: 'flag', operator: 'flag_evaluates_to', value: 'red' }], rollout_percentage: 100 }] };
await fetch(home + '/batch/', { method: 'POST', body: JSON.stringify({ api_key: token, batch: [{ event: '$groupidentify', distinct_id: 'x', properties: { $group_type: 'company', $group_key: 'c1', $group_set: { size: 10 } } }] }) }); await api('groups_types/');
flags['company-50'] = { aggregation_group_type_index: 0, groups: [{ properties: [], rollout_percentage: 50 }], multivariate: { variants: [{ key: 'x', rollout_percentage: 50 }, { key: 'y', rollout_percentage: 50 }] } };
flags['company-big'] = { aggregation_group_type_index: 0, groups: [{ properties: [{ key: 'size', type: 'group', group_type_index: 0, operator: 'gt', value: 5 }], rollout_percentage: 100 }] };
// A condition for people in a flag for companies, a long row of flags that need each other, and days that begin where the server is.
flags['company-or-person'] = { aggregation_group_type_index: 0, groups: [{ properties: [], rollout_percentage: 20 }, { properties: [person('plan', 'exact', 'pro')], rollout_percentage: 60, aggregation_group_type_index: null }], multivariate: { variants: [{ key: 'x', rollout_percentage: 50 }, { key: 'y', rollout_percentage: 50 }] } };
for (let i = 0; i < 9; i++) flags['row-' + i] = { groups: [{ properties: i ? [{ key: 'row-' + (i - 1), type: 'flag', operator: 'flag_evaluates_to', value: true }] : [], rollout_percentage: 95 }] };
for (const [i, [op, v]] of [['is_date_after', '2026-06-01'], ['is_date_before', '2026-06-01 03:30:00'], ['is_date_after', '2026-06-01T02:00:00Z'], ['is_date_before', '2026-01-15']].entries()) flags['moment-' + i] = { groups: [{ properties: [person('moment', op, v)], rollout_percentage: 100 }] };
flags['early'] = { early_exit: true, groups: [{ properties: [person('plan', 'exact', 'pro')], rollout_percentage: 30 }, { properties: [], rollout_percentage: 100 }] };
for (const [key, filters] of Object.entries(flags).sort(([a], [b]) => (a === 'three-steps') - (b === 'three-steps'))) { const r = await api('feature_flags/', { key, name: '', filters }); if (r.id) continue; if (JSON.stringify(filters).includes('([')) delete flags[key]; else console.log('NOT MADE', key, r); }
const node = new PostHog(token, { host: home, personalApiKey: 'k', featureFlagsPollingInterval: 1e6 }); node.on('error', e => console.log('error', String(e))); await node.reloadFeatureFlags();
let same = 0, bad = []; const plans = ['pro', 'free', 'team', 'Premium', ''], cities = ['München', 'MÜNCHEN', 'łódź', 'Hoorn', 'ŁÓDŹ', 'Unna'], started = Date.now();
const props_of = i => ({ plan: plans[i % 5], n: i % 9, since: `${2025 + (i % 5 > 0)}-${String(i % 12 + 1).padStart(2, '0')}-10`, vip: i % 2 === 0, moment: `2026-0${i % 2 ? 6 : 1}-${i % 2 ? '01' : '15'}T0${i % 8}:00:00${i % 3 ? 'Z' : ''}`, city: cities[i % 6], version: `${i % 7 === 3 ? 'v' : ''}${i % 3}.${i % 5}.${i % 4}` });
// Of every fifth person the server knows the properties already, and the app doesn't say them again.
const known = Array.from({ length: 400 }, (_, i) => i * 5); await fetch(home + '/batch/', { method: 'POST', body: JSON.stringify({ api_key: token, batch: known.map(i => ({ event: '$identify', distinct_id: `person_${i}`, properties: { $set: props_of(i) } })) }) }); await wait(4500);
await Promise.all(Array.from({ length: 8 }, async (_, w) => { for (let i = w; i < 2000; i += 8) {
  const id = `person_${i}`, props = props_of(i);
  const mine = await (await fetch(home + '/flags/?v=2', { method: 'POST', body: JSON.stringify({ token, distinct_id: id, ...(i % 5 ? { person_properties: props } : {}), groups: { company: 'c' + i % 40 }, group_properties: { company: { size: i % 11 } } }) })).json();
  const theirs = await node.getAllFlags(id, { personProperties: Object.fromEntries(Object.entries(props).map(([k, v]) => [k, String(v)])), onlyEvaluateLocally: true, groups: { company: 'c' + i % 40 }, groupProperties: { company: { size: String(i % 11) } } });
  for (const key of Object.keys(flags)) { const f = mine.flags[key], a = f.enabled ? f.variant ?? true : false, b = theirs[key] ?? '?'; if (hard.has(key) && b === '?') continue; if (a === b) same++; else bad.push([key, id, a, b, JSON.stringify(props)]); }
} }));
console.log(`${same} the same, ${bad.length} different, in ${Date.now() - started} ms`); for (const b of bad.slice(0, 12)) console.log('FAIL ' + b.join(' | '));
// Flags for some parts of an app only.
const made = await api('feature_flags/', { key: 'docs-only', filters: { groups: [{ properties: [], rollout_percentage: 100 }] }, evaluation_contexts: ['docs'] });
for (const parts of [undefined, ['docs', 'x'], ['app']]) {
  const part = new PostHog(token, { host: home, personalApiKey: 'k', featureFlagsPollingInterval: 1e6, evaluationContexts: parts }); await part.reloadFeatureFlags();
  const mine = (await (await fetch(home + '/flags/?v=2', { method: 'POST', body: JSON.stringify({ token, distinct_id: 'x', evaluation_contexts: parts }) })).json()).flags['docs-only']?.enabled, theirs = (await part.getAllFlags('x', { onlyEvaluateLocally: true }))['docs-only'];
  if (!made.id || mine !== theirs) { bad.push('parts'); console.log('FAIL', parts, mine, theirs); } await part.shutdown();
}
const payload = await node.getFeatureFlagPayload('three-ways', 'person_1', 'red'); if (payload?.color !== 'red') bad.push(['payload', payload]);
await node.shutdown(); server.kill(); await wait(300); fs.rmSync(dir, { recursive: true }); process.exit(bad.length ? 1 : 0);
