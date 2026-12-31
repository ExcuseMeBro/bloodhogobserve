"""Sends requests that no SDK would send, and checks that the server refuses them and goes on: python3 bench/odd.py ./bloodstat"""
import atexit, gzip, json, os, re, shutil, subprocess, sys, tempfile, time, http.client
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
port, folder = int(os.environ.get('PORT', 7872)), tempfile.mkdtemp()
server = subprocess.Popen([sys.argv[1], '--data', folder + '/data', '--port', str(port)], stdout=open(folder + '/out', 'w'), stderr=subprocess.STDOUT, env={**os.environ, 'BLOODSTAT_KEY': 'key_odd'})
atexit.register(server.kill)
def ask(path, body=b'', method='POST', **headers):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=20); c.request(method, path, body, {k.replace('_', '-'): v for k, v in headers.items()})
    try: r = c.getresponse(); return r.status, r.read()
    except http.client.RemoteDisconnected: time.sleep(.3); return 'no answer', b''
for _ in range(200):
    try: ask('/health', method='GET'); break
    except OSError: time.sleep(.05)
token = re.search(r'phc_\w+', open(folder + '/out').read())[0]
def event(properties=b'{}', name=b'"odd"', more=b''): return b'{"api_key":"' + token.encode() + b'","event":' + name + b',"distinct_id":"someone"' + more + b',"properties":' + properties + b'}'
def sql(q): s, b = ask('/api/projects/1/query/', json.dumps({'query': q}).encode(), Authorization='Bearer key_odd'); return s, json.loads(b)
deep = lambda n, v=b'1': b'[' * n + v + b']' * n
failed = 0
def check(name, got, want):
    global failed; ok = got in want if isinstance(want, tuple) else got == want
    if server.poll() is not None: print('THE SERVER STOPPED at', name, open(folder + '/out').read()[-600:]); sys.exit(1)
    if not ok: failed += 1
    print('ok  ' if ok else 'FAIL', name, '' if ok else f'{str(got)[:200]}, not {want}')
taken = 0
for name, body, want in [
    ('nothing', b'', 400), ('null', b'null', 400), ('a number', b'12', 400), ('an empty list without a token', b'[]', 401), ('half a request', event()[:-3], 400), ('text after it', event() + b'x', 400),
    ('no person', b'{"api_key":"' + token.encode() + b'","event":"x"}', 200), ('an unknown token', event().replace(token.encode(), b'phc_nobody'), 401),
    ('letters that are no UTF-8', event(b'{"\xff\xfe":"\xc3\x28"}', b'"\xff"'), (200, 400)), ('a zero in a name', event(b'{"a\\u0000b":"c\\u0000d"}', b'"x\\u0000y"'), 200), ('half a pair', event(b'{"a":"\\ud800"}'), (200, 400)),
    ('huge numbers', event(b'{"a":1e999999,"b":-1e-999999,"c":' + b'9' * 5000 + b'}'), 200), ('names that look like ours', event(b'{".event":"x","":"y",".":"z"}'), 200),
    ('before Christ', event(more=b',"timestamp":"0000-01-01T00:00:00.000Z"'), 200), ('the year 9999', event(more=b',"timestamp":"9999-12-31T23:59:59.999Z"'), 200), ('no date', event(more=b',"timestamp":"yesterday"'), 200), ('a date of 19 digits', event(more=b',"timestamp":"9223372036854775807","sent_at":"1970-01-01T00:00:00.000Z"'), 200),
    ('a clock in the year 9999', event(more=b',"timestamp":"2026-12-01T00:00:00.000Z","sent_at":"9999-12-31T23:59:59.999Z"'), 200), ('a far offset', event(more=b',"offset":1e300'), 200), ('an offset in the future', event(more=b',"offset":-1e300'), 200),
    ('lists in lists', event(b'{"a":' + deep(200) + b'}'), (200, 400)), ('a million lists in lists', event(b'{"a":' + deep(1_000_000) + b'}'), (200, 400)), ('a million open lists', event(b'{"a":' + b'[' * 1_000_000), 400),
    ('a deep error', event(b'{"$exception_list":' + deep(300_000) + b'}', b'"$exception"'), (200, 400)), ('a deep person', event(b'{"$set":' + deep(300_000) + b'}'), (200, 400)), ('a list of a million', event(b'{"a":[' + b'1,' * 1_000_000 + b'1]}'), 200),
    ('a long name', event(b'{"a":1}', b'"' + b'n' * 1_000_000 + b'"'), 200), ('a long value', event(b'{"a":"' + b'v' * 5_000_000 + b'"}'), 200), ('ten thousand names', event(b'{' + b','.join(b'"n%d":1' % i for i in range(10_000)) + b'}'), 413),
]:
    status, answer = ask('/e/', body); check(name, status, want); taken += status == 200 and name not in ('no person',)
check('a zip that grows to 200 MB', ask('/e/', gzip.compress(event(b'{"a":"' + b'0' * 200_000_000 + b'"}'), 1), Content_Encoding='gzip')[0], 400)
check('half a zip', ask('/e/', gzip.compress(event())[:-9], Content_Encoding='gzip')[0], 400)
check('a form without data', ask('/e/', b'data=%%%')[0], 400)
piece = lambda data, more=b'': b'[{"event":"$snapshot","properties":{"token":"' + token.encode() + b'","distinct_id":"x","$session_id":"s1"' + more + b',"$snapshot_data":' + data + b'}}]'
for name, data in [('nothing', b'[]'), ('a number', b'7'), ('lists in lists', deep(500_000)), ('odd times', b'[{"type":3,"timestamp":1e300,"data":{"source":2,"type":2}},{"type":4,"timestamp":-5,"data":7}]')]: check('a recording with ' + name, ask('/s/', piece(data))[0], (200, 400))
check('an odd session', ask('/s/', piece(b'[{"type":4,"timestamp":1,"data":{}}]', b',"$session_id":"../../x"'))[0], (200, 400))
# Heat: places that can't be, addresses that aren't, and all that a stranger could send.
heat = lambda data, more=b'"$viewport_width":1440,"$viewport_height":900': ask('/e/', event(b'{' + more + b',"$heatmap_data":' + data + b'}', b'"$$heatmap"'))[0]
spot = b'{"x":10,"y":20,"target_fixed":false,"type":"click"}'
for name, data in [('nothing', b'{}'), ('a list', b'[' + spot + b']'), ('a number', b'7'), ('no address', b'{"":[' + spot + b']}'), ('a path outside', b'{"../../x":[' + spot + b'],"://":[' + spot + b']}'), ('wide letters', '{"https://é.example/é😀?é#/é":[{"x":1,"y":2,"type":"click"}]}'.encode()), ('a long address', b'{"https://a.example/' + b'a' * 100_000 + b'":[' + spot + b']}'),
                   ('far places', b'{"https://a.example/":[{"x":1e300,"y":-1e300,"type":"click"},{"x":-9e18,"y":1,"type":"click"},{"x":65535,"y":1000000,"type":"click"}]}'), ('odd places', b'{"https://a.example/":[1,null,[],{},{"x":"1","y":[],"type":7},{"x":null,"y":null,"type":"click","target_fixed":"yes"}]}'), ('lists in lists', b'{"https://a.example/":' + deep(300_000) + b'}'), ('100,000 places', b'{"https://a.example/":[' + b','.join([spot] * 100_000) + b']}'), ('20,000 addresses', b'{' + b','.join(b'"https://a.example/%d":[%s]' % (i, spot) for i in range(20_000)) + b'}')]:
    check('heat with ' + name, heat(data), (200, 400))
for more in [b'"$viewport_width":0,"$viewport_height":0', b'"$viewport_width":1e300,"$viewport_height":-1', b'"$viewport_width":"wide"', b'"$prev_pageview_pathname":7,"$prev_pageview_max_scroll":{}', b'"$prev_pageview_pathname":"\ud800","$prev_pageview_max_scroll":1e300,"$current_url":"x"']: check('heat on an odd screen: ' + str(more)[:40], heat(b'{"https://a.example/":[' + spot + b']}', more), (200, 400))
check('events that count', sql('SELECT count() FROM events')[1].get('results'), [[taken]])
check('no odd times', sql("SELECT countIf(timestamp > now() + INTERVAL 1 DAY), countIf(timestamp < '1970-01-01') FROM events")[1].get('results'), [[0, 0]])
far = ['now() - INTERVAL 99999999999999 YEAR', 'now() + INTERVAL 1e300 SECOND', 'toDateTime(1e300) + 1e300', "toDate('2026-01-01') - 1e300", 'toStartOfMonth(toDateTime(-1e300))', "dateDiff('month', toDateTime(-1e300), toDateTime(1e300))", 'round(1.5, 1e300)', 'substring(event, -9e18, 9e18)', 'properties.a[-1]', 'toUnixTimestamp64Milli(toDateTime(9e99))', 'toHour(toDateTime(-9e99))', 'intDiv(1, 0), 5 % 0, 1 / 0', "toDate('9999999-99-99')", 'sum(toFloat(properties.a)), max(properties.a), quantile(1e300)(properties.a)']
for q in ['', 'SELECT', '(' * 100_000, 'SELECT ' + '(' * 100_000 + '1', 'SELECT ' + '-' * 100_001 + '1', 'SELECT ' + 'NOT ' * 50_000 + '1', "SELECT '" + 'x' * 1_000_000, 'SELECT ' + 'if(1,' * 3000, 'SELECT 1 LIMIT 99999999999999999999 OFFSET 99999999999999999999', 'SELECT * FROM (' * 5000, "SELECT match('" + 'a' * 60 + "', '(a+)+b')"] + [f'SELECT {x} FROM events' for x in far]:
    t = time.time(); check('SQL: ' + q[:60], sql(q)[0], (200, 400)); t = time.time() - t
    if t > 2: check('it took ' + str(round(t, 1)) + ' s', 'slow', 'fast')
c = http.client.HTTPConnection('127.0.0.1', port); c.request('GET', '/login?key=key_odd'); cookie = c.getresponse().getheader('set-cookie').split(';')[0]
for path in ['/heatmaps', '/heatmaps?page=%ff%00&kind=x&screen=y&range=z', '/heatmaps?kind=scrolling&screen=phone&range=all', '/heatmaps/places?page=https%3A%2F%2Fa.example%2F', '/heatmaps/places?page=%27%5C&kind=scrolling', '/heatmaps/places', '/?range=all', '/?range=24h', '/events', '/people', '/person?id=someone', '/errors', '/replays', '/replay?id=s1', '/?f=%00%3D%ff&range=x', '/people?find=%25%5C_%27', '/sql?q=%ff&as=line', '/event?id=1&at=1e300', '/event?id=1&at=-9e18', '/person?id=' + 'x' * 5000, '/sql?as=number&q=SELECT+max(toFloat(properties.a))+FROM+events']:
    check('page ' + path[:50], ask(path, method='GET', Cookie=cookie)[0], (200, 404))
api = lambda path, method='GET', body=b'': ask('/api/projects/1/' + path, body, method, Authorization='Bearer key_odd')
wide = '[{"key":"' + 'k' * 3000 + '","value":[' + ','.join('"%d"' % i for i in range(2000)) + '],"operator":"exact"}]'
for path in ['heatmaps/', 'heatmaps/?limit=0&date_from=all', 'heatmaps/?type=%ff&viewport_width_min=99999999999999999999', 'heatmaps/?date_from=1e300&date_to=-1e300', 'heatmaps/?date_from=-%E2%82%AC', 'heatmaps/?limit=0&offset=999999999', 'heatmaps/?url_pattern=' + quote('(' * 5000), 'heatmaps/?url_pattern=' + quote('(a+)+b*é'), 'heatmaps/?url_exact=%F0%9F%98%80://%E2%82%AC', 'heatmaps/?type=scrolldepth&aggregation=unique_visitors', 'events/?limit=99999999999999999999&offset=-1', 'events/?limit=1000&offset=9999999', 'events/?after=9999-99-99', 'events/?after=1e300&before=-1e300', 'events/?properties=' + '%5B' * 2500, 'events/?properties=%7B%22type%22:%22AND%22,%22values%22:7%7D', 'events/?properties=' + quote(wide), 'events/?where=%5B%22' + '(' * 3000 + '%22%5D', 'events/?where=' + quote('["1) OR (1"]'), 'events/%ff%00/', 'events/' + 'f' * 5000,
             'persons/?search=%25%5C%27_%ff', 'persons/ffffffff-b10d-8000-8000-000000000000/', 'persons/18446744073709551616/', 'persons/?properties=%5B%7B%22key%22:%22a%22,%22operator%22:%22regex%22,%22value%22:%22(((%22%7D%5D', 'session_recordings/?date_from=-99999999999d', 'session_recordings/?date_from=-%E2%82%AC', 'session_recordings/s1/snapshots/?source=blob_v2', 'session_recordings/..%2F..%2Fsettings.json/snapshots/?source=x', 'error_tracking/issues/%27/', 'insights/blood/', 'insights/99999999999999999999/', 'dashboards/2/',
             'groups/?group_type_index=-1', 'groups/find?group_type_index=0&group_key=%27', 'event_definitions/?limit=0&search=%ff', 'property_definitions/?limit=1000', '', '//////', 'events/x/y/z/']:
    t = time.time(); check('API ' + path[:60], api(path)[0], (200, 400, 404, 414, 431)); t = time.time() - t
    if t > 2: check('it took ' + str(round(t, 1)) + ' s', 'slow', 'fast')
for path, method, body in [('insights/', 'POST', b''), ('insights/', 'POST', b'{"name":7,"query":[]}'), ('insights/', 'POST', b'{"name":"x","query":{"source":' + deep(100_000) + b'}}'), ('insights/1/', 'PATCH', b'nope'), ('insights/1/', 'DELETE', b''), ('error_tracking/issues/x/', 'PATCH', b'{"status":["resolved"]}'), ('error_tracking/issues/', 'PATCH', b'{}'), ('query/', 'POST', b'{"query":{"query":7,"values":[1]}}'), ('query/', 'POST', b'{"query":{"query":"SELECT {a}","values":{"a":{"b":' + deep(1000) + b'}}}}'), ('query/', 'GET', b''), ('events/', 'POST', b'{}'), ('persons/1/', 'DELETE', b'')]:
    check(f'API {method} {path} {body[:30]}', api(path, method, body)[0], (400, 404, 405))
# Source maps: whatever is uploaded, the server goes on, and meanwhile it answers others.
sets, u64 = 'error_tracking/symbol_sets/', lambda n: n.to_bytes(8, 'little')
def packed(script, text, kind=2, version=1): return b'posthog_error_tracking' + version.to_bytes(4, 'little') + kind.to_bytes(4, 'little') + u64(len(script)) + script + u64(len(text)) + text
def ticket(chunk, body): s, b = api(sets + 'bulk_start_upload', 'POST', json.dumps({'symbol_sets': [{'chunk_id': chunk, 'content_hash': 'h', 'content_length': len(body)}], 'force': True}).encode()); return json.loads(b)['id_map'][chunk]
def upload(chunk, body):
    t = ticket(chunk, body); url = t['presigned_put_url']; s = ask(url[url.index('/api/'):], body, 'PUT')[0]
    return s, s == 200 and api(sets + 'bulk_finish_upload', 'POST', json.dumps({'content_hashes': {t['symbol_set_id']: 'h'}}).encode())[0]
def failing(frames, value='odd'): return event(b'{"$exception_list":[{"type":"E","value":"' + value.encode() + b'","stacktrace":{"type":"raw","frames":' + json.dumps(frames).encode() + b'}}]}', b'"$exception"')
def frame(chunk, line=1, col=1): return {'platform': 'web:javascript', 'function': 'x', 'filename': 'https://a.example/x.js', 'lineno': line, 'colno': col, 'in_app': True, 'chunk_id': chunk}
def seen(value): return json.loads(api('events/?event=$exception&limit=1&where=' + quote(json.dumps([f"properties.$exception_list LIKE '%{value}%'"])))[1])['results'][0]['properties']['$exception_list'][0]['stacktrace']['frames']
for path, method, body in [('bulk_start_upload', 'POST', b''), ('bulk_start_upload', 'POST', b'{"symbol_sets":' + deep(100_000) + b'}'), ('bulk_start_upload', 'POST', b'{"symbol_sets":[{"chunk_id":7}]}'), ('bulk_start_upload', 'POST', json.dumps({'symbol_sets': [{'chunk_id': 'x' * 300}]}).encode()), ('bulk_check_upload', 'POST', b'{"symbol_sets":{}}'), ('bulk_finish_upload', 'POST', b'{"content_hashes":{"../../../etc/passwd":"h"}}'), ('bulk_finish_upload', 'POST', b'{"content_hashes":{"%s":"h"}}' % ('é' * 18).encode()), ('bulk_finish_upload', 'POST', b'{"content_hashes":[]}'), ('nothing', 'POST', b'{}'), ('', 'GET', b''), ('upload', 'POST', b'')]:
    check(f'maps {method} {path} {body[:30]}', api(sets + path, method, body)[0], (400, 403, 404, 405))
address = ticket('mine', b'x' * 40)['presigned_put_url']; address = address[address.index('/api/'):]
for bad in ['/api/projects/1/' + sets + 'upload', '/api/projects/1/' + sets + 'upload?for=..%2F..%2Fx.00.99999999999999&sign=', address[:-1], address + '0', address.replace('for=', 'for=0'), address.replace('sign=', 'sign=%ff'), address.replace('.', '%2F..%2F', 1), address.replace('projects/1/', 'projects/%ff/') + 'x']: check('an upload at ' + bad[-50:], {ask(bad, b'posthog_error_tracking' + b'x' * 40, m)[0] for m in ('PUT', 'POST')}, {403})
for m in ('GET', 'DELETE', 'PUT', 'POST'): check(f'an empty upload with {m}', ask(address, b'', m)[0], 400)
bomb = b'posthog_error_tracking\2\0\0\0\2\0\0\0\1\x28\xb5\x2f\xfd\0\x58' + b'\xfa\xff\x0f\x20' * 100_000
good = b'{"sources":["a.js"],"sourcesContent":["%s"],"mappings":"AAAA"}'
for name, body, why in [('a Hermes map', packed(b'', b'{}', 3), None), ('another version', packed(b'', b'{}', version=9), None), ('only the start', packed(b'a', b'{}')[:30], None),
    ('no zip', b'posthog_error_tracking\2\0\0\0\2\0\0\0\1' + b'z' * 1000, 'damaged'), ('a zip that grows to 13 GB', bomb, 'larger than'), ('a length that is a lie', packed(b'a', b'{}').replace(u64(1), b'\xff' * 8), 'damaged'), ('no JSON', packed(b'a', b'\xff\xfe'), 'damaged'),
    ('lists in lists', packed(b'a', b'{"mappings":' + deep(1_000_000) + b'}'), 'damaged'), ('far numbers', packed(b'a', b'{"sources":["a"],"mappings":"' + b'gggggggggggggB,' * 10 + b'"}'), 'damaged'), ('two million places', packed(b'a' * 100, b'{"sources":["a"],"mappings":"' + b'AAAA,' * 2_000_000 + b'"}'), 'a'),
    ('ten million brackets', packed(b'(' * 10_000_000, good % b''), 'a.js'), ('a million functions', packed(b'()=>{};' * 1_000_000, good % b''), 'a.js'), ('a million names', packed(b'a', b'{"names":[' + b'"n",' * 1_000_000 + b'"n"],"sources":["a.js"],"mappings":"AAAAA"}'), 'a.js'), ('a million files', packed(b'a', b'{"sources":["a.js"' + b',"b"' * 1_000_000 + b'],"mappings":"AAAA"}'), 'a.js'),
    ('a hundred thousand sections', packed(b'a', b'{"sections":[' + b','.join(b'{"offset":{"line":%d,"column":0},"map":{"sources":["a.js"],"mappings":"AAAA"}}' % i for i in range(100_000)) + b']}'), 'a.js'), ('one line of 20 MB', packed(b'a', good % (b'x' * 20_000_000)), 'a.js'), ('a million lines', packed(b'a', good % (b'x\\n' * 1_000_000)), 'a.js')]:
    got = upload(name, body)
    if why is None: check('a map: ' + name, got[0], 400); continue
    check('a map: ' + name, list(got), [200, 201]); slowest, end = 0, time.time() + 30
    ask('/e/', failing([frame(name)], name))
    while time.time() < end:
        t = time.time(); f = seen(name)[0]; slowest = max(slowest, time.time() - t)
        if why in f.get('source', '') + f.get('resolve_failure', ''): break
        time.sleep(.02)
    check('  what came of it', why in f.get('source', '') + f.get('resolve_failure', ''), True); check('  others could go on', slowest < 1, True)
for value, at in [('a line too far', frame('one line of 20 MB', 2 ** 63, 2 ** 63)), ('half a line', frame('one line of 20 MB', 1.5, 1)), ('below zero', frame('one line of 20 MB', -1, -1)), ('a text', frame('one line of 20 MB', '1', '1')), ('a number as name', frame(7)), ('no script', frame('')), ('wide letters', frame('é€😀' * 1000)), ('claims', {**frame('nobody'), 'resolved': True, 'source': 7, 'context': 'x'})]:
    check('a frame with ' + value, ask('/e/', failing([at], value))[0], 200); check('  and shown', len(seen(value)), 1)
t = time.time(); check('a hundred thousand frames', ask('/e/', failing([frame('two million places', 1, i % 50 + 1) for i in range(100_000)], 'many frames'))[0], 200); t = time.time() - t; check('  in time', t < 2 or t, True)
t = time.time(); check('  and shown', len(seen('many frames')), 100_000); t = time.time() - t; check('  in time', t < 4 or t, True)
for path in ('/errors', '/error?id=' + json.loads(api('error_tracking/issues/?limit=1')[1])['results'][0]['fingerprint']): check('after odd maps: ' + path[:20], ask(path, method='GET', Cookie=cookie)[0], 200)
# Any kind of value under every name that means something to the server, and then every page that uses it.
names = ['$session_id', '$window_id', 'distinct_id', '$anon_distinct_id', 'alias', 'token', '$exception_list', '$exception_type', '$exception_message', '$set', '$set_once', '$unset', '$group_set', '$group_type', '$group_key', '$groups', '$el_text', '$event_type', '$elements_chain', '$pathname', '$current_url', '$referring_domain', '$browser', '$timezone', '$lib', '$issue', '$issue_type', '$heatmap_data', '$viewport_width', '$viewport_height', '$prev_pageview_pathname', '$prev_pageview_max_scroll', '$web_vitals_LCP_value', 'uuid', 'timestamp']
values = ['5', '-1.5e300', 'true', 'null', '""', '"text"', '[]', '[1,"a",null,{}]', '{}', '{"a":{"b":[1]}}', '"2026-12-01"', '"01a1c93b-9888-731f-8b27-3bb52b454142"', '[{"type":5,"value":{},"stacktrace":7}]', '{"plan":null,"email":7,"name":[1]}']
kinds = ['$pageview', '$identify', '$set', '$groupidentify', '$exception', '$autocapture', '$create_alias', '$merge_dangerously', '$snapshot', '$$heatmap', '$pageleave']
made = [f'{{"api_key":"{token}","event":"{kind}","distinct_id":"kinds","properties":{{"{name}":{value}}}}}' for kind in kinds for name in names for value in values] + [f'{{"api_key":"{token}","event":{v},"distinct_id":{w},"properties":{x},"$set":{v},"uuid":{w}}}' for v in values for w in values for x in ('{}', '7', 'null')]
statuses = [ask('/e/', m.encode())[0] for m in made]; check(f'{len(made):,} events with odd values', set(statuses) <= {200, 400, 401}, True)
odd_pages = ['/', '/?range=24h', '/events', '/people', '/person?id=kinds', '/errors', '/errors?show=solved', '/replays', '/heatmaps', '/setup'] + ['/api/projects/1/' + x for x in ('events/?limit=1000', 'persons/', 'persons/?distinct_id=kinds', 'groups_types/', 'groups/?group_type_index=0', 'error_tracking/issues/', 'event_definitions/', 'property_definitions/', 'session_recordings/')]
for path in odd_pages: check('after odd values: ' + path, ask(path, method='GET', Cookie=cookie)[0], 200)
for q in ['SELECT uniq($session_id), uniq(person_id), uniq(distinct_id) FROM events', 'SELECT * FROM sessions LIMIT 1000', 'SELECT * FROM persons LIMIT 1000', 'SELECT person.properties.email, person.properties.name, count() FROM events GROUP BY 1, 2']: check('after odd values: ' + q[:50], sql(q)[0], 200)
# Two hundred events of the same moment, spread over files and memory, come back once each. So does every chart of twenty that are made at once.
for k in range(4): ask('/batch/', json.dumps({'api_key': token, 'batch': [{'event': 'same', 'distinct_id': f'p{i}', 'timestamp': '2026-12-01T10:00:00.000Z'} for i in range(50)]}).encode())
path, ids = '/api/projects/1/events/?event=same&limit=7', []
while path: page = json.loads(ask(path, method='GET', Cookie=cookie)[1]); ids += [e['id'] for e in page['results']]; path = page['next'] and page['next'].split(str(port), 1)[1]
check('pages of the same moment', [len(ids), len(set(ids))], [200, 200])
with ThreadPoolExecutor(20) as pool: got = list(pool.map(lambda i: json.loads(api('insights/', 'POST', json.dumps({'name': f'c{i}', 'query': {'kind': 'HogQLQuery', 'query': 'SELECT 1'}}).encode())[1])['id'], range(20)))
check('twenty charts at once', [len(set(got)), json.loads(api('insights/')[1])['count']], [20, 20])
with ThreadPoolExecutor(20) as pool: list(pool.map(lambda i: api(f'insights/{i}/', 'DELETE'), got))
check('and gone at once', json.loads(api('insights/')[1])['count'], 0)
# A text may only be cut between letters, so letters of two to four bytes go on every place.
letters = ['x' * i + ch + 'y' * (36 - i - len(ch.encode())) for ch in 'é€😀' for i in range(37 - len(ch.encode()))]
check('ids with wide letters', ask('/batch/', json.dumps({'api_key': token, 'batch': [{'event': x, 'distinct_id': x, 'properties': {'$session_id': x, '$pathname': x, '$el_text': x, '$browser': x, '$referring_domain': 'www.' + x, '$elements_chain': f'a:attr__name="{x}";b'}} for x in letters]}).encode())[0], 200)
for start in ['/', '/events', '/people', '/person?id=', '/events?person=', '/events?event=', '/people?find=', '/replay?id=', '/?f=$browser%3D', '/?f=$referring_domain%3D', '/static/', '/_/', '/heatmaps?page=', '/heatmaps/places?page=https://', '/api/heatmap/?url_exact=https://', '/api/heatmap/?date_from=-', '/login?next=/'] + ['/api/projects/1/' + x for x in ('persons/', 'persons/?distinct_id=', 'events/', 'events/?after=', 'session_recordings/?date_from=-', 'insights/', 'groups/?group_type_index=')]:
    check('wide letters: ' + start, {ask(start + ('' if start in ('/', '/events', '/people') else quote(x)), method='GET', Cookie=cookie)[0] for x in letters} <= {200, 303, 400, 404}, True)
q = "SELECT event AS a, cutFragment('a?b#c') FROM events WHERE properties.$browser = 'x' LIMIT 1"
check('wide letters in SQL', {sql(q[:i] + ch + q[i:])[0] for ch in 'é€😀' for i in range(len(q) + 1)} <= {200, 400}, True)
with open(f'/proc/{server.pid}/status') if os.path.exists('/proc') else os.popen(f'ps -o rss= -p {server.pid}') as f: text = f.read(); mb = int(re.search(r'VmRSS:\s+(\d+)' if 'VmRSS' in text else r'(\d+)', text)[1]) // 1024; print(f'memory at the end: {mb} MB')
server.terminate(); check_exit = server.wait(20); shutil.rmtree(folder); print('All fine.' if not failed else f'{failed} went wrong.'); sys.exit(bool(failed))
