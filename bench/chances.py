"""Makes 60 experiments, and compares what Bloodstat says about each with PostHog's own statistics, which need numpy: python3 bench/chances.py ./bloodstat"""
import http.client, json, os, random, shutil, subprocess, sys, tempfile, time, types
from concurrent.futures import ThreadPoolExecutor
from statistics import NormalDist
BIN, PORT, D = sys.argv[1], int(os.environ.get('PORT', 7879)), tempfile.mkdtemp(); random.seed(int((sys.argv + ['3'])[2]))
# PostHog's code, at the version in tools/package.json. Of scipy it only needs the normal distribution.
version = json.load(open(os.path.dirname(os.path.abspath(__file__)) + '/../tools/package.json'))['posthog']; files = ['bayesian/' + x for x in ('__init__', 'method', 'priors', 'tests', 'utils')] + ['shared/' + x for x in ('__init__', 'enums', 'statistics', 'utils', 'cuped')]
def fetch(f):
    text = subprocess.run(['curl', '-sfL', f'https://raw.githubusercontent.com/PostHog/posthog/{version}/products/experiments/stats/{f}.py'], capture_output=True, check=True, text=True).stdout; path = f'{D}/code/products/experiments/stats/{f}.py'
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'w').write(text if 'from __future__' in text else 'from __future__ import annotations\n' + text)
with ThreadPoolExecutor(10) as pool: list(pool.map(fetch, files))
for f in ('products', 'products/experiments', 'products/experiments/stats'): open(f'{D}/code/{f}/__init__.py', 'w').close()
import dataclasses
frozen = types.ModuleType('posthog.dataclasses'); frozen.frozen = lambda c=None, **k: dataclasses.dataclass(frozen=True, **k)(c) if c else lambda c: dataclasses.dataclass(frozen=True, **k)(c); sys.modules['posthog'] = types.ModuleType('posthog'); sys.modules['posthog.dataclasses'] = frozen
class norm:
    sf = staticmethod(lambda x, loc=0, scale=1: 1 - NormalDist(float(loc), float(scale)).cdf(float(x)))
    cdf = staticmethod(lambda x, loc=0, scale=1: NormalDist(float(loc), float(scale)).cdf(float(x)))
    ppf = staticmethod(lambda p, loc=0, scale=1: [norm.ppf(x, loc, scale) for x in p] if isinstance(p, (list, tuple)) else NormalDist(float(loc), float(scale)).inv_cdf(float(p)))
stats = types.ModuleType('scipy.stats'); stats.norm = norm; sys.modules['scipy'] = types.ModuleType('scipy'); sys.modules['scipy.stats'] = stats; sys.path.insert(0, D + '/code')
from products.experiments.stats.bayesian.method import BayesianMethod
from products.experiments.stats.shared.statistics import ProportionStatistic, SampleMeanStatistic, StatisticError

p = subprocess.Popen([BIN, '--data', D + '/d', '--port', str(PORT)], env={**os.environ, 'BLOODSTAT_KEY': 'k'}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); c = http.client.HTTPConnection('127.0.0.1', PORT)
for _ in range(200):
    try: c.request('GET', '/health'); c.getresponse().read(); break
    except OSError: time.sleep(.05); c = http.client.HTTPConnection('127.0.0.1', PORT)
def ask(path, body): c.request('POST', path, json.dumps(body), {'Authorization': 'Bearer k'}); return json.loads(c.getresponse().read())
token, now, failed, sure, reasons = json.load(open(D + '/d/settings.json'))['token'], time.time(), 0, 0, set()
stamp = lambda t: time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(t)) + '.%03dZ' % int(t % 1 * 1000)
for i in range(60):
    share, n, chance = i % 2 == 0, [random.randrange(40, 400) for _ in 'ab'], [random.uniform(.05, .6) for _ in 'ab']; sums = [[0, 0, 0], [0, 0, 0]]; events = []
    for arm in (0, 1):
        for k in range(n[arm]):
            who, t, total = f'e{i}a{arm}p{k}', now - random.uniform(4000, 86400), 0
            events.append({'event': '$feature_flag_called', 'distinct_id': who, 'timestamp': stamp(t), 'properties': {'$feature_flag': f'f{i}', '$feature_flag_response': 'ab'[arm]}})
            # Some did it before they saw anything. That has nothing to do with it.
            if random.random() < .1: events.append({'event': f'did{i}', 'distinct_id': who, 'timestamp': stamp(t - 60), 'properties': {'x': 1000}})
            for _ in range(random.choice([1, 1, 2]) if random.random() < chance[arm] else 0): x = random.randrange(1, 100); total += 1 if share else x; events.append({'event': f'did{i}', 'distinct_id': who, 'timestamp': stamp(t + random.uniform(1, 3000)), 'properties': {'x': x}})
            y = min(total, 1) if share else total; sums[arm][0] += 1; sums[arm][1] += y; sums[arm][2] += y * y
    random.shuffle(events); ask('/batch/', {'api_key': token, 'batch': events}); node = {'kind': 'EventsNode', 'event': f'did{i}'}
    metric = {'metric_type': 'funnel', 'series': [node]} if share else {'metric_type': 'mean', 'source': {**node, 'math': 'sum', 'math_property': 'x'}}
    e = ask('/api/projects/1/experiments/', {'name': f'e{i}', 'feature_flag_key': f'f{i}', 'start_date': stamp(now - 90000), 'metrics': [metric], 'parameters': {'feature_flag_variants': [{'key': 'a', 'rollout_percentage': 50}, {'key': 'b', 'rollout_percentage': 50}]}})
    r = ask('/api/projects/1/query/', {'query': {'kind': 'ExperimentQuery', 'experiment_id': e['id'], 'metric': metric}}); a, b = r['baseline'], r['variant_results'][0]
    try: kind = (lambda n, s, q: ProportionStatistic(n=n, sum=s)) if share else (lambda n, s, q: SampleMeanStatistic(n=n, sum=s, sum_squares=q)); want = BayesianMethod().run_test(kind(*sums[1]), kind(*sums[0])) if min(n) >= 50 else None
    except StatisticError as why: want = None; reasons.add(str(why)[:200])
    ok = [[x['number_of_samples'], x['sum'], x['sum_squares']] for x in (a, b)] == sums and (b['chance_to_win'] is None if want is None else abs(b['chance_to_win'] - want.chance_to_win) < 1e-6 and all(abs(x - y) < 1e-6 for x, y in zip(b['credible_interval'], want.credible_interval)))
    sure += want is not None; failed += not ok
    if not ok: print('FAIL', i, sums, want, a, b)
print(f'{60 - failed} of 60 experiments the same, {sure} of them with a chance'); [print('  PostHog says nothing because', r) for r in sorted(reasons)]; p.terminate(); p.wait(); shutil.rmtree(D); sys.exit(bool(failed))
