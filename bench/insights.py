"""Asks for trends, funnels and retention, and works the same out in plain Python: python3 bench/insights.py ./bloodstat"""
import collections, datetime as dt, http.client, itertools, json, os, random, shutil, statistics, subprocess, sys, tempfile, time
BIN, PORT = sys.argv[1], int(os.environ.get('PORT', 7877)); D = tempfile.mkdtemp(); random.seed(int((sys.argv + ['7'])[2])); env = {**os.environ, 'TZ': 'UTC', 'BLOODSTAT_KEY': 'k'}
now = dt.datetime.now(dt.timezone.utc); today = now.replace(hour=0, minute=0, second=0, microsecond=0)
ev = []
for i in range(30000):
    t = now - dt.timedelta(seconds=random.expovariate(1 / (9 * 86400)))
    ev.append({'uuid': '01a1c93b-9888-731f-8b27-%012x' % i, 'event': random.choices(['view', 'add', 'pay', 'other'], [60, 20, 10, 10])[0], 'distinct_id': 'p%d' % int(random.triangular(0, 3000, 100)), 'timestamp': t.strftime('%Y-%m-%dT%H:%M:%S.') + '%03dZ' % (t.microsecond // 1000), 'properties': {'browser': random.choice(['Chrome', 'Safari', 'Firefox', None]), 'amount': random.randrange(1, 100)}})
# Some things happen in the same millisecond, in any order.
for a in random.sample(ev, 3000): ev.append({**a, 'uuid': '01a1c93b-9888-731f-8b28-%012x' % len(ev), 'event': random.choice(['view', 'add', 'pay'])})
random.shuffle(ev)
open(D + '/e', 'w').write('\n'.join(map(json.dumps, ev))); subprocess.run([BIN, 'import', D + '/e', '--data', D + '/d'], env=env, capture_output=True)
p = subprocess.Popen([BIN, '--data', D + '/d', '--port', str(PORT)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(.8)
def ask(q):
    c = http.client.HTTPConnection('127.0.0.1', PORT); t = time.time(); c.request('POST', '/api/projects/1/query/', json.dumps({'query': q}), {'Authorization': 'Bearer k'}); r = json.loads(c.getresponse().read())
    if 'results' not in r: print('ERROR', r)
    return r.get('results')
T = lambda e: dt.datetime.strptime(e['timestamp'], '%Y-%m-%dT%H:%M:%S.%fZ').replace(tzinfo=dt.timezone.utc)
for e in ev: e['t'] = T(e)
failed = 0
def check(name, a, b): global failed; failed += a != b; print('ok  ' if a == b else 'FAIL', name, '' if a == b else f'\n   ours {str(a)[:400]}\n   want {str(b)[:400]}')
node = lambda e, **k: {'kind': 'EventsNode', 'event': e, 'name': e, **k}
# trends
start = today - dt.timedelta(days=14); inside = [e for e in ev if e['t'] >= start]
days = [(start + dt.timedelta(days=i)).strftime('%Y-%m-%d') for i in range(15)]
r = ask({'kind': 'InsightVizNode', 'source': {'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('view'), node('view', math='dau'), node('pay', math='sum', math_property='amount'), node('pay', math='median', math_property='amount', properties=[{'key': 'browser', 'value': ['Chrome'], 'operator': 'exact', 'type': 'event'}])]}})
by = collections.defaultdict(list)
for e in inside: by[e['t'].strftime('%Y-%m-%d')].append(e)
check('days', r[0]['days'], days); check('total', r[0]['data'], [sum(e['event'] == 'view' for e in by[d]) for d in days]); check('people', r[1]['data'], [len({e['distinct_id'] for e in by[d] if e['event'] == 'view'}) for d in days])
check('sum', r[2]['data'], [sum(e['properties']['amount'] for e in by[d] if e['event'] == 'pay') for d in days])
check('median', r[3]['data'], [statistics.median(x) if (x := [e['properties']['amount'] for e in by[d] if e['event'] == 'pay' and e['properties']['browser'] == 'Chrome']) else 0 for d in days])
r = ask({'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('view')], 'breakdownFilter': {'breakdown': 'browser', 'breakdown_type': 'event'}, 'interval': 'week'})
want = {b: sum(e['event'] == 'view' and e['properties']['browser'] == b for e in inside) for b in ['Chrome', 'Safari', 'Firefox', None]}
check('split', {(None if x['breakdown_value'].startswith('$$_') else x['breakdown_value']): x['count'] for x in r}, want)
r = ask({'kind': 'TrendsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('pay'), node('view')], 'trendsFilter': {'formula': 'A / B * 100'}}); check('formula', [round(x, 6) for x in r[0]['data']], [round(sum(e['event'] == 'pay' for e in by[d]) / max(1, sum(e['event'] == 'view' for e in by[d])) * 100, 6) for d in days])
# funnels
def furthest(events, steps, window):
    # What PostHog's funnel-udf/src/steps.rs does with steps in their order.
    ways = [None] * len(steps); best = []
    for t, g in itertools.groupby(events, key=lambda e: e['t']):
        g = list(g); fits = [[i for i, s in enumerate(steps) if s(e)] for e in g]; mixed = any(f != fits[0] for f in fits)
        for i, n in sorted((i, n) for n, f in enumerate(fits) for i in f) if mixed else [(i, n) for n, f in enumerate(fits) for i in reversed(f)]:
            before = ways[i - 1] if i else []
            if before is None or i and ((t - before[0][0]).total_seconds() > window or mixed and any(x[1] == g[n]['uuid'] for x in before)): continue
            start = before[0][0] if before else t
            if ways[i] and ways[i][0][0] == start: continue
            ways[i] = before + [(t, g[n]['uuid'])]
            if i >= len(best): best = ways[i]
        if ways[-1]: break
    return [x[0] for x in best]
def funnel(steps, window, events, part=None):
    people = collections.defaultdict(list)
    for e in sorted(events, key=lambda e: e['t']): people[e['distinct_id']].append(e)
    out = collections.defaultdict(lambda: [[] for _ in steps])
    for es in people.values():
        w = furthest(es, steps, window)
        if not w: continue
        k = None
        if part: k = next((e['properties'][part] for e in es if steps[0](e) and e['properties'][part] is not None), None)
        for i, t in enumerate(w): out[k][i].append((t - w[i - 1]).total_seconds() if i else 0)
    return out
steps = [lambda e: e['event'] == 'view', lambda e: e['event'] == 'add', lambda e: e['event'] == 'pay' and e['properties']['amount'] > 20]
q = {'kind': 'FunnelsQuery', 'dateRange': {'date_from': '-14d'}, 'series': [node('view'), node('add'), node('pay', properties=[{'key': 'amount', 'value': 20, 'operator': 'gt', 'type': 'event'}])], 'funnelsFilter': {'funnelWindowInterval': 3, 'funnelWindowIntervalUnit': 'day'}}
r = ask(q); want = funnel(steps, 3 * 86400, inside)[None]
check('funnel', [x['count'] for x in r], [len(x) for x in want]); check('funnel times', [(round(x['average_conversion_time'], 2), round(x['median_conversion_time'], 2)) for x in r[1:]], [(round(statistics.mean(x), 2), round(statistics.median(x), 2)) for x in want[1:]])
r = ask({**q, 'breakdownFilter': {'breakdown': 'browser'}}); want = funnel(steps, 3 * 86400, inside, 'browser')
check('funnel split', {(None if x[0]['breakdown_value'].startswith('$$_') else x[0]['breakdown_value']): [s['count'] for s in x] for x in r}, {k: [len(x) for x in v] for k, v in want.items()})
# retention
for kind in ('retention_first_time', 'retention_recurring'):
    r = ask({'kind': 'RetentionQuery', 'retentionFilter': {'period': 'Day', 'totalIntervals': 8, 'targetEntity': {'id': 'view', 'type': 'events'}, 'returningEntity': {'id': 'pay', 'type': 'events'}, 'retentionType': kind}})
    ds = [(today - dt.timedelta(days=7 - i)).date() for i in range(8)]; seen = collections.defaultdict(set); back = collections.defaultdict(set)
    for e in ev:
        if e['event'] == 'view': seen[e['distinct_id']].add(e['t'].date())
        if e['event'] == 'pay': back[e['distinct_id']].add(e['t'].date())
    if kind.endswith('first_time'): seen = {k: {min(v)} for k, v in seen.items()}
    want = [[sum(d in v for v in seen.values())] + [sum(d in v and ds[i + k] in back[p] for p, v in seen.items()) for k in range(1, 8 - i)] for i, d in enumerate(ds)]
    check(kind, [[v['count'] for v in x['values']] for x in r], want)
p.terminate(); p.wait(); shutil.rmtree(D); sys.exit(bool(failed))
