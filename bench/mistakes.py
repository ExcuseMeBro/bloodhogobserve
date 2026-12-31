"""Makes every mistake: it takes good requests for flags, cohorts, experiments, surveys and questions, and misspells, empties or
changes each field in turn. First to make something, and then to change something that is for everybody. Bloodstat has to refuse
that, or do what the good request does. Never something else without a word. Then it asks for each of them, changes one thing in
the answer, and sends all of it back, or makes a copy of it. That has to do the same as sending only the change. At last it opens
the page of each and presses Save, and nothing may change: python3 bench/mistakes.py ./bloodstat"""
import atexit, collections, copy, datetime as dt, html.parser, http.client, json, os, shutil, subprocess, sys, tempfile, time, urllib.parse
BIN, PORT, D = sys.argv[1], int(os.environ.get('PORT', 7881)), tempfile.mkdtemp()
server = subprocess.Popen([BIN, '--data', D + '/d', '--port', str(PORT)], env={**os.environ, 'BLOODSTAT_KEY': 'k', 'TZ': 'UTC'}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
atexit.register(lambda: (server.kill(), server.wait(), shutil.rmtree(D, True))); wire = http.client.HTTPConnection('127.0.0.1', PORT)
def ask(method, path, body=None):
    for _ in range(200):
        try: wire.request(method, path, json.dumps(body) if body is not None else None, {'Authorization': 'Bearer k'}); r = wire.getresponse(); t = r.read(); break
        except OSError: wire.close(); time.sleep(.02)
    return r.status, json.loads(t) if t[:1] in b'{[' and t else None
ask('GET', '/health'); api = lambda m, p, b=None: ask(m, '/api/projects/1/' + p, b); token = json.load(open(D + '/d/settings.json'))['token']

# --- Good requests
person = lambda key, op, value: {'key': key, 'type': 'person', 'operator': op, 'value': value}; variants = [{'key': 'control', 'rollout_percentage': 50}, {'key': 'test', 'rollout_percentage': 50}]
deed = lambda value, **more: {'type': 'behavioral', 'key': 'paid', 'event_type': 'events', 'value': value, 'time_value': 30, 'time_interval': 'day', **more}
event = lambda name, **more: {'kind': 'EventsNode', 'event': name, 'name': name, **more}; big = {'key': 'big', 'type': 'event', 'operator': 'exact', 'value': ['true']}; since = lambda days: (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).strftime('%Y-%m-%dT%H:%M:%SZ')
def groups(*g, **more): return {'filters': {'groups': list(g), **more}}
def within(*v, how='AND'): return {'filters': {'properties': {'type': how, 'values': list(v)}}}
def goods(payers, first, trial): return [
    ('feature_flags', {'active': True, **groups({'properties': [person('plan', 'exact', ['pro']), person('n', 'gte', 10)], 'rollout_percentage': 60}, {'properties': [person('city', 'is_set', 'is_set'), person('plan', 'icontains', 'fr')], 'rollout_percentage': 50})}),
    ('feature_flags', groups({'properties': [{'key': 'id', 'type': 'cohort', 'value': payers, 'operator': 'not_in'}], 'rollout_percentage': 100, 'variant': 'test'}, {'properties': [{'key': str(first), 'type': 'flag', 'operator': 'flag_evaluates_to', 'value': 'control'}], 'rollout_percentage': 40}, multivariate={'variants': variants}, payloads={'test': '1'})),
    ('feature_flags', groups({'properties': [{'key': 'size', 'type': 'group', 'group_type_index': 0, 'operator': 'gt', 'value': 3}], 'rollout_percentage': 100}, {'properties': [person('n', 'lt', 9)], 'rollout_percentage': 100, 'aggregation_group_type_index': None}, aggregation_group_type_index=0)),
    ('feature_flags', {'active': False, 'evaluation_runtime': 'client', **groups({'properties': [person('plan', 'is_not', ['pro'])], 'rollout_percentage': 100})}),
    ('feature_flags', {'evaluation_runtime': 'server', 'evaluation_contexts': ['docs'], 'bucketing_identifier': 'distinct_id', **groups({'properties': [person('plan', 'regex', '^(pro|team)$'), person('born', 'is_date_after', '2000-01-25')], 'rollout_percentage': 100}, {'properties': [person('version', 'semver_lt', '1.8.0'), person('n', 'not_between', [3, 9])], 'rollout_percentage': 90}, early_exit=True, holdout={'id': 3, 'exclusion_percentage': 10})}),
    ('cohorts', within({'type': 'OR', 'values': [person('plan', 'exact', ['pro']), person('n', 'lt', 12)]}, {'type': 'AND', 'values': [{**person('city', 'exact', 'Hoorn'), 'negation': True}]})),
    ('cohorts', within(deed('performed_event', event_filters=[big]), {'key': 'id', 'type': 'cohort', 'value': payers, 'negation': True})),
    ('cohorts', within(deed('performed_event_multiple', operator='gte', operator_value=2, negation=False), {**deed('performed_event', negation=True), 'key': 'read'}, how='OR')),
    ('cohorts', within(deed('performed_event_sequence', seq_event='read', seq_event_type='events', seq_time_value=4, seq_time_interval='day'))), ('cohorts', within(deed('stopped_performing_event', seq_time_value=4, seq_time_interval='day'))),
    ('cohorts', within(deed('restarted_performing_event', time_value=5, seq_time_value=3, seq_time_interval='day'))), ('cohorts', within(deed('performed_event_regularly', operator='gte', operator_value=1, min_periods=2, total_periods=6, time_value=1))),
    ('cohorts', within({'type': 'behavioral', 'key': 'paid', 'event_type': 'events', 'value': 'performed_event', 'explicit_datetime': '-6d', 'explicit_datetime_to': '-2d'})),
    ('cohorts', {'is_static': True, **within(deed('performed_event_first_time'))}), ('cohorts', {'query': {'kind': 'HogQLQuery', 'query': "SELECT person_id FROM events WHERE event = 'read'"}}),
    ('experiments', {'start_date': since(9), 'feature_flag': {'filters': {'groups': [{'properties': [], 'rollout_percentage': 40}], 'multivariate': {'variants': variants}}, 'ensure_experience_continuity': False}}),
    ('experiments', {'start_date': since(9), 'parameters': {'rollout_percentage': 30, 'feature_flag_variants': variants}, 'stats_config': {'method': 'bayesian', 'baseline_variant_key': 'test'}, 'metrics': [{'kind': 'ExperimentMetric', 'metric_type': 'funnel', 'goal': 'increase', 'series': [event('paid', properties=[big])], 'conversion_window': 4, 'conversion_window_unit': 'day'}]}),
    ('experiments', {'start_date': since(9), 'end_date': since(1), 'exposure_criteria': {'filterTestAccounts': False, 'multiple_variant_handling': 'first_seen', 'exposure_config': {'kind': 'ExperimentEventExposureConfig', 'event': 'shown', 'properties': [{**big, 'key': 'wide'}]}}, 'metrics': [{'kind': 'ExperimentMetric', 'metric_type': 'mean', 'source': event('paid', math='sum', math_property='amount')}]}),
    ('surveys', {'start_date': since(9), 'type': 'popover', 'schedule': 'always', 'responses_limit': 50, 'linked_flag_id': first, 'conditions': {'url': '/pricing', 'urlMatchType': 'icontains', 'selector': '.x', 'deviceTypes': ['Mobile'], 'seenSurveyWaitPeriodInDays': 7, 'linkedFlagVariant': 'test', 'events': {'values': [{'name': 'paid'}], 'repeatedActivation': True}}}),
    ('surveys', {'start_date': since(9), 'targeting_flag_filters': {'groups': [{'properties': [person('plan', 'exact', ['pro'])], 'rollout_percentage': 100}]}}),
    ('query', {'kind': 'TrendsQuery', 'interval': 'day', 'dateRange': {'date_from': '-7d', 'date_to': '-1d'}, 'properties': [person('n', 'gte', 4)], 'series': [event('paid', math='sum', math_property='amount', properties=[big]), event('read', math='dau')], 'breakdownFilter': {'breakdown': 'plan', 'breakdown_type': 'person', 'breakdown_limit': 2}, 'trendsFilter': {'formula': 'A + B', 'smoothingIntervals': 2}}),
    ('query', {'kind': 'TrendsQuery', 'interval': 'week', 'dateRange': {'date_from': '-6d', 'explicitDate': True}, 'series': [event('paid', custom_name='Paid')], 'trendsFilter': {'display': 'BoldNumber'}}),
    ('query', {'kind': 'TrendsQuery', 'dateRange': {'date_from': since(6)[:10], 'date_to': since(2)}, 'properties': {'type': 'AND', 'values': [{'type': 'OR', 'values': [person('plan', 'exact', 'pro'), person('n', 'gt', 30)]}]}, 'series': [event('paid')], 'breakdownFilter': {'breakdowns': [{'property': 'plan', 'type': 'person'}]}, 'trendsFilter': {'formulaNodes': [{'formula': 'A * 2', 'custom_name': 'Twice'}], 'display': 'ActionsLineGraphCumulative'}}),
    ('query', {'kind': 'FunnelsQuery', 'dateRange': {'date_from': '-10d'}, 'series': [event('$identify'), event('paid', properties=[big])], 'funnelsFilter': {'funnelWindowInterval': 5, 'funnelWindowIntervalUnit': 'day', 'breakdownAttributionType': 'last_touch', 'funnelOrderType': 'ordered'}, 'breakdownFilter': {'breakdown': 'plan', 'breakdown_type': 'person', 'breakdown_limit': 2}}),
    ('query', {'kind': 'RetentionQuery', 'dateRange': {'date_from': '-8d', 'date_to': '-1d'}, 'retentionFilter': {'period': 'Day', 'totalIntervals': 5, 'targetEntity': {'id': 'paid', 'type': 'events', 'name': 'paid'}, 'returningEntity': {'id': 'read', 'type': 'events'}, 'retentionType': 'retention_first_time', 'cumulative': True}}),
    ('query', {'kind': 'HogQLQuery', 'query': 'SELECT event, count() FROM events WHERE properties.amount > {least} GROUP BY event', 'values': {'least': 20}}),
    ('query', {'kind': 'ExperimentQuery', 'experiment_id': trial, 'metric': {'kind': 'ExperimentMetric', 'metric_type': 'mean', 'goal': 'increase', 'source': event('paid', math='sum', math_property='amount', properties=[big]), 'conversion_window': 4, 'conversion_window_unit': 'day'}}),
]

# --- People with a plan, a number and a city. Some paid, some read, and all saw an experiment. Each works for one of six companies.
who = [f'p{i}' for i in range(48)]; events = []
def add(days, w, name, **props): events.append({'uuid': '01a1c93b-9888-731f-8b27-%012x' % len(events), 'event': name, 'distinct_id': w, 'timestamp': since(days), 'properties': props})
for i, w in enumerate(who):
    add(9, w, '$identify', **{'$set': {'plan': ['pro', 'free', 'team'][i % 3], 'n': i, 'born': f'2000-01-{i % 28 + 1:02}', 'version': f'1.{i % 12}.0', **({'city': 'Hoorn'} if i % 2 else {})}})
    for k in range(1 + i % 4 if i % 4 < 3 else 0): add(7.6 - (i * 1.7 + k * 2.9) % 7.5, w, 'paid', big=i % 8 < 3, amount=10 + i + k)
    if i % 5 < 2: add(6.9 - (i * 2.3) % 6.8, w, 'read')
    for g, (kind, body) in enumerate(goods(0, 0, 0)):
        if kind == 'experiments': add(8.5, w, '$feature_flag_called', **{'$feature_flag': f'good{g}', '$feature_flag_response': variants[i % 2]['key']}); add(8.4, w, 'shown', wide=i % 7 > 0, **{f'$feature/good{g}': variants[i % 5 > 1]['key']})
    add(8.5, w, '$feature_flag_called', **{'$feature_flag': 'trial', '$feature_flag_response': variants[i % 2]['key']})
for i in range(6): add(9, 'p0', '$groupidentify', **{'$group_type': 'company', '$group_key': f'c{i}', '$group_set': {'size': i}})
ask('POST', '/batch/', {'api_key': token, 'historical_migration': True, 'batch': events}); time.sleep(.6); api('GET', 'groups_types/')
payers = api('POST', 'cohorts/', {'name': 'Payers', **within(person('n', 'gt', 20))})[1]['id']; first = api('POST', 'feature_flags/', {'key': 'first', **groups({'properties': [person('n', 'lt', 30)], 'rollout_percentage': 100}, multivariate={'variants': variants})})[1]['id']
GOOD = goods(payers, first, api('POST', 'experiments/', {'name': 'trial', 'feature_flag_key': 'trial', 'start_date': since(9)})[1]['id'])

# --- What comes of a request
def flag(key):
    out = {}; get = lambda w, i=0, **more: (lambda f: f and (f.get('variant') or f['enabled']))(ask('POST', '/flags/?v=2', {'token': token, 'distinct_id': w, 'groups': {'company': f'c{i % 6}'}, **more})[1]['flags'].get(key))
    for i, w in enumerate(who): out[w] = get(w, i, evaluation_contexts=['docs'], evaluation_runtime='server')
    return {**out, 'another part of the app': get('p2', evaluation_contexts=['app'], evaluation_runtime='server'), 'a browser': get('p2', evaluation_runtime='client')}
members = lambda n: sorted(r[0] for r in api('POST', 'query/', {'query': {'kind': 'HogQLQuery', 'query': f'SELECT distinct_id FROM events WHERE person_id IN COHORT {n} GROUP BY distinct_id'}})[1]['results'])
def survey(key, r):
    s = next((x for x in ask('GET', '/api/surveys/?token=' + token)[1]['surveys'] if x['name'] == key), None)
    return s and {'when': {k: v for k, v in (s['conditions'] or {}).items() if v}, 'how': [s['type'], s['schedule'], r['responses_limit']], 'flag': s.get('linked_flag_key'), 'aim': s.get('targeting_flag_key') and flag(s['targeting_flag_key'])}
def outcome(kind, key, r):
    if kind == 'experiments': return flag(key), [api('POST', 'query/', {'query': {'kind': 'ExperimentQuery', 'experiment_id': r['id'], 'metric': m}})[1] for m in r['metrics'] or []] if r['start_date'] else None
    return flag(key) if kind == 'feature_flags' else members(r['id']) if kind == 'cohorts' else survey(key, r) if kind == 'surveys' else r.get('results', r)
ALSO = {'feature_flags': lambda k: {'key': k}, 'cohorts': lambda k: {'name': k}, 'experiments': lambda k: {'name': k, 'feature_flag_key': k}, 'surveys': lambda k: {'name': k, 'questions': [{'type': 'open', 'question': 'Why?'}]}}
OPEN = {'feature_flags': groups({'properties': [], 'rollout_percentage': 100}), 'cohorts': within(person('n', 'gte', 0)), 'experiments': {}, 'surveys': {}}
def send(kind, key, body, change):
    """Makes it, or changes one that is for everybody. Then what comes of it."""
    if kind == 'query': s, r = api('POST', 'query/', {'query': body}); return s, r, outcome(kind, key, r) if s < 300 else None
    if change: s, r = api('POST', kind + '/', {**ALSO[kind](key), **OPEN[kind]}); s, r = api('PATCH', f'{kind}/{r["id"]}/', body) if s == 201 else (s, r)
    else: s, r = api('POST', kind + '/', {**ALSO[kind](key), **body})
    got = outcome(kind, key, r) if s < 300 else None
    for k, find in ((kind, 'search='), ('feature_flags', 'key=')) if kind != 'feature_flags' else ((kind, 'key='),):
        for x in api('GET', f'{k}/?{find}{key}')[1]['results']: api('DELETE', f'{k}/{x["id"]}/')
    return s, r, got

# --- Mistakes
def paths(x, at=()):
    for k, v in x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else []: yield at + (k,); yield from paths(v, at + (k,))
def at_path(x, at):
    for k in at: x = x[k]
    return x
def wrong(x, at):
    """The request with one mistake at this place, and what it is."""
    v, k = at_path(x, at), at[-1]
    def of(change): y = copy.deepcopy(x); change(at_path(y, at[:-1])); return y
    if isinstance(k, str):
        yield 'misspelled', of(lambda o: o.update({k + 'x': o.pop(k)})); yield 'capital', of(lambda o: o.update({k[0].upper() + k[1:]: o.pop(k)}))
        # One level too high, next to where it belongs.
        if len(at) > 1 and isinstance(at[-2], str) and k not in at_path(x, at[:-2]): y = of(lambda o: o.pop(k)); at_path(y, at[:-2])[k] = v; yield 'one level up', y
    for what, new in (('null', None), ('in a list', [v]), ('in an object', {'value': v}), ('as text', v if isinstance(v, str) else json.dumps(v)), ('empty text', ''), ('empty list', []), ('empty object', {}), ('a number', 7), ('true', True)): yield what, of(lambda o: o.__setitem__(k, new))
    if isinstance(v, str): yield 'another word', of(lambda o: o.__setitem__(k, v + 'x'))
    if isinstance(v, list) and len(v) == 1: yield 'without the list', of(lambda o: o.__setitem__(k, v[0]))
# Where PostHog reads nothing as "I say nothing about this", and so does Bloodstat.
SILENT = {'evaluation_runtime', 'evaluation_contexts', 'holdout', 'explicit_datetime_to', 'stats_config', 'baseline_variant_key', 'metrics', 'event', 'math', 'conversion_window', 'conversion_window_unit', 'exposure_criteria', 'exposure_config', 'end_date', 'schedule', 'responses_limit', 'properties', 'rollout_percentage', 'operator', 'variant', 'event_filters', 'start_date', 'feature_flag', 'parameters', 'conditions', 'url', 'urlMatchType', 'selector', 'deviceTypes', 'seenSurveyWaitPeriodInDays', 'linkedFlagVariant', 'events', 'repeatedActivation', 'targeting_flag_filters'}
def fine(kind, body, at, what, change):
    """Whether this isn't a mistake that somebody can see, but another request that makes sense."""
    v, k, own = at_path(body, at), next((x for x in reversed(at) if isinstance(x, str)), ''), isinstance(at[-1], str)
    if what == 'another word' or what == 'a number' and type(v) in (int, float) or what == 'true' and isinstance(v, bool): return True
    if k == 'key' and what == 'a number': return at[0] != 'filters' or 'groups' in at
    # Every part of a question can be null or empty in PostHog's schema, but for its kind and its events.
    if kind == 'query' and (what == 'null' and (k != 'type' or 'breakdowns' in at) or what == 'empty object' and k in ('dateRange', 'breakdownFilter', 'trendsFilter', 'funnelsFilter', 'targetEntity', 'returningEntity', 'retentionFilter') or at[0] == 'values' or at[0] == 'properties' and k == 'values' and what in ('empty object', 'empty list')): return True
    if what == 'empty object' and k == 'properties' or what == 'empty text' and k in ('explicit_datetime_to', 'formula', 'custom_name', 'label') or what == 'empty list' and k in ('metrics', 'evaluation_contexts', 'breakdown', 'breakdowns', 'formulaNodes'): return True
    if what == 'empty object' and at[-1] in ('stats_config', 'exposure_criteria', 'exposure_config'): return True
    if k == 'value' and what in ('as text', 'empty text', 'empty list', 'a number', 'true'): return True
    if what == 'null' and k in SILENT and own or what == 'empty text' and k in ('variant', 'url', 'urlMatchType', 'selector', 'linkedFlagVariant') or what == 'empty list' and k in ('properties', 'event_filters', 'deviceTypes'): return True
    if what == 'empty object' and at in (('feature_flag',), ('feature_flag', 'filters'), ('parameters',), ('conditions',), ('conditions', 'events')) or at == ('conditions', 'events', 'values') and what in ('null', 'empty list'): return True
    # As in PostHog, no filters change nothing, and no groups are nobody.
    if change and (at, what) in ((('filters',), 'empty object'), (('filters', 'groups'), 'empty list')): return True
    # A fixed cohort without conditions is a list that is empty.
    return bool(body.get('is_static')) and what in ('null', 'empty object', 'empty list') and at in (('filters',), ('filters', 'properties'), ('filters', 'properties', 'values'))

n = collections.Counter(); strange = []; started = time.time()
for g, (kind, body) in enumerate(GOOD):
    # A share is of other people under another name, so every request has the same one.
    key = f'good{g}'; s, r, want = send(kind, key, body, False); assert s < 300, (kind, body, r)
    for change in (False, True) if kind != 'query' else (False,):
        # The people on a fixed list stay the same, and SQL doesn't go together with conditions.
        if change and kind == 'cohorts' and ('is_static' in body or 'query' in body): continue
        s, r, same = send(kind, key, body, change); assert s < 300 and same == want, (kind, change, body, r, want, same)
        for at in paths(body):
            for what, bad in wrong(body, at):
                s, r, got = send(kind, key, bad, change); n['tried'] += 1
                if s >= 500: strange.append((kind, at, what, s, r))
                if s >= 300: n['refused'] += 1; continue
                sense = got != want and fine(kind, body, at, what, change); n['do the same'] += got == want; n['are another request that makes sense'] += sense
                if got != want and not sense: strange.append((f'{g} {kind}' + (', changed' if change else ''), at, what, bad if len(sys.argv) > 2 else None, want, got))
# --- Whole answers with one change in them
third = api('POST', 'feature_flags/', {'key': 'third', **groups({'properties': [person('n', 'lt', 5)], 'rollout_percentage': 100})})[1]['id']; ninety_five = [{'key': 'control', 'rollout_percentage': 95}, {'key': 'test', 'rollout_percentage': 5}]
CHANGES = {
    'feature_flags': [{'active': False}, {'active': True}, {'evaluation_contexts': ['app']}, {'evaluation_runtime': 'client'}, groups({'properties': [person('n', 'lt', 7)], 'rollout_percentage': 100}, multivariate=None, payloads={}, aggregation_group_type_index=None, holdout=None)],
    'cohorts': [within(person('n', 'lt', 5)), within({**deed('performed_event'), 'key': 'read'})],
    'experiments': [{'update_feature_flag_params': True, 'parameters': {'rollout_percentage': 7}}, {'update_feature_flag_params': True, 'parameters': {'feature_flag_variants': ninety_five}}, {'end_date': since(2)}, {'metrics': [{'kind': 'ExperimentMetric', 'metric_type': 'mean', 'source': event('read')}]}, {'exposure_criteria': {'multiple_variant_handling': 'exclude'}}, {'stats_config': {'method': 'bayesian', 'baseline_variant_key': 'control'}}],
    'surveys': [{'linked_flag_id': third, 'conditions': {'url': '/a'}}, {'linked_flag_id': None, 'conditions': {'url': '/a'}}, {'targeting_flag_id': third}, {'targeting_flag_filters': {'groups': [{'properties': [person('n', 'lt', 7)], 'rollout_percentage': 100}]}}, {'conditions': {'url': '/b', 'urlMatchType': 'exact'}}, {'responses_limit': 5}, {'schedule': 'once'}],
}
def merged(x, change): return {**x, **{k: {**(x.get(k) or {}), **v} if k == 'parameters' else v for k, v in change.items()}}
def clear(kind, key):
    for k, find in ((kind, 'search='), ('feature_flags', 'key=')) if kind != 'feature_flags' else ((kind, 'key='),):
        for x in api('GET', f'{k}/?{find}{key}')[1]['results']: api('DELETE', f'{k}/{x["id"]}/')
trips = collections.Counter()
for g, (kind, body) in enumerate(GOOD):
    if kind == 'query': continue
    key = f'good{g}'; path = lambda r: f'{kind}/{r["id"]}/'
    def after(do):
        """What comes of it if this is done with a new one."""
        r = api('POST', kind + '/', {**ALSO[kind](key), **body})[1]; s, r = do(r); got = outcome(kind, key, r) if s < 300 else 'refused'; clear(kind, key); return got
    def again(whole, drop=()): clear(kind, key); return api('POST', kind + '/', {k: v for k, v in whole.items() if k not in drop})
    for change in CHANGES[kind]:
        want = after(lambda r: api('PATCH', path(r), change))
        for how, do in (('all of it back', lambda r: api('PATCH', path(r), merged(api('GET', path(r))[1], change))), ('a copy', lambda r: again(merged(api('GET', path(r))[1], change))), ('a copy without its number', lambda r: again(merged(api('GET', path(r))[1], change), ('id',)))):
            if want == 'refused': continue
            got = after(do); trips['whole answers with one change'] += 1
            if got != want: strange.append((f'{g} {kind}, {how}', tuple(change), 'changed', change, want, got))
    # Its flag changes by itself. Sending back what the API says about the other one leaves that alone.
    if kind in ('experiments', 'surveys'):
        def own(r): f = r.get('feature_flag') or r.get('targeting_flag'); return f and f['id']
        def less(r):
            r = api('GET', path(r))[1]
            # The flag of a survey has its number in its name, so a share would be of other people each time.
            if own(r): assert api('PATCH', f'feature_flags/{own(r)}/', groups({'properties': [person('n', 'lt', 3)], 'rollout_percentage': 100}))[0] == 200
            return api('GET', path(r))
        want, got = after(less), after(lambda r: api('PATCH', path(r), less(r)[1])); trips['flags that changed by themselves'] += 1
        if got != want: strange.append((f'{g} {kind}, all of it back', ('its flag',), 'changed before', None, want, got))
# --- The page of everything, saved as it is
class Form(html.parser.HTMLParser):
    """What a browser would send for the form with a button that says save."""
    def __init__(self, page): super().__init__(); self.forms, self.now, self.text, self.choice = [], None, None, None; self.feed(page)
    def handle_starttag(self, tag, at):
        at = dict(at); at = {k: v or '' for k, v in at.items()}
        if tag == 'form': self.now = []; self.forms.append(self.now)
        elif self.now is None: return
        elif tag == 'input' and 'name' in at: self.now.append([at['name'], at.get('value', '')])
        elif tag == 'textarea': self.now.append([at['name'], '']); self.text = self.now[-1]
        elif tag == 'select': self.now.append([at['name'], None]); self.choice = self.now[-1]
        elif tag == 'option' and self.choice and (self.choice[1] is None or 'selected' in dict(at)): self.choice[1] = at['value']
        elif tag == 'button' and at.get('value') == 'save': self.now.append(['do', 'save'])
    def handle_endtag(self, tag): self.now = None if tag == 'form' else self.now; self.text = None if tag == 'textarea' else self.text; self.choice = None if tag == 'select' else self.choice
    def handle_data(self, x):
        if self.text: self.text[1] += x
def page(method, path, body=None):
    wire.request(method, path, body, {'Cookie': cookie, 'Content-Type': 'application/x-www-form-urlencoded'}); r = wire.getresponse(); return r.status, r.read().decode()
wire.request('GET', '/login?key=k'); r = wire.getresponse(); r.read(); cookie = (r.getheader('Set-Cookie') or '').split(';')[0]
for g, (kind, body) in enumerate(GOOD):
    if kind not in ('feature_flags', 'cohorts', 'surveys'): continue
    key, where = f'good{g}', {'feature_flags': '/flag', 'cohorts': '/cohort', 'surveys': '/survey'}[kind]
    # A survey can only change until it starts.
    draft = {**ALSO[kind](key), **{k: v for k, v in body.items() if not (kind == 'surveys' and k == 'start_date')}}; begin = lambda r: api('PATCH', f'surveys/{r["id"]}/', {'start_date': since(1)})[1] if kind == 'surveys' else r
    r = api('POST', kind + '/', draft)[1]; want = outcome(kind, key, begin(r)); clear(kind, key)
    r = api('POST', kind + '/', draft)[1]; form = next((f for f in Form(page('GET', f'{where}?id={r["id"]}')[1]).forms if ['do', 'save'] in f), None)
    s, text = page('POST', where, urllib.parse.urlencode([tuple(x) for x in form])) if form else ('no form', ''); got = outcome(kind, key, begin(r)) if s == 303 else (s, text.split('class="wrong">')[1].split('<')[0] if 'class="wrong">' in text else ''); clear(kind, key); trips['pages saved as they are'] += 1
    if got != want: strange.append((f'{g} {kind}', ('its page',), 'saved', None, want, got))
short = lambda x: json.dumps(x) if len(json.dumps(x)) < 90 else f'{sum(v not in (None, False) for v in x.values())} people' if isinstance(x, dict) and 'p1' in x else f'{len(x)} people' if isinstance(x, list) and x and isinstance(x[0], str) else ' '.join(short(y) for y in x)[:200] if isinstance(x, (list, tuple)) else json.dumps(x)[:200]
for x in strange: print('  '.join(map(str, [x[0], '.'.join(map(str, x[1])), x[2], *([f'was {short(x[4])}, now {short(x[5])}'] if len(x) > 5 else x[3:])])), *([json.dumps(x[3])] if len(x) > 5 and x[3] else []))
print(', '.join(f'{v:,} {k}' for k, v in n.items()) + '. Also ' + ', '.join(f'{v:,} {k}' for k, v in trips.items()) + f'. {len(strange)} do something else without a word. In {time.time() - started:.0f} s.'); sys.exit(bool(strange))
