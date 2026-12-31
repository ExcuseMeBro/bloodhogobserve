"""Sends requests that no SDK would send, and checks that the server refuses them and goes on: python3 bench/odd.py ./bloodstat"""
import gzip, json, os, re, shutil, subprocess, sys, tempfile, time, http.client
port, folder = int(os.environ.get('PORT', 7872)), tempfile.mkdtemp()
server = subprocess.Popen([sys.argv[1], '--data', folder + '/data', '--port', str(port)], stdout=open(folder + '/out', 'w'), stderr=subprocess.STDOUT, env={**os.environ, 'BLOODSTAT_KEY': 'key_odd'})
def ask(path, body=b'', method='POST', **headers):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=20); c.request(method, path, body, {k.replace('_', '-'): v for k, v in headers.items()}); r = c.getresponse(); return r.status, r.read()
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
check('events that count', sql('SELECT count() FROM events')[1].get('results'), [[taken]])
check('no odd times', sql("SELECT countIf(timestamp > now() + INTERVAL 1 DAY), countIf(timestamp < '1970-01-01') FROM events")[1].get('results'), [[0, 0]])
far = ['now() - INTERVAL 99999999999999 YEAR', 'now() + INTERVAL 1e300 SECOND', 'toDateTime(1e300) + 1e300', "toDate('2026-01-01') - 1e300", 'toStartOfMonth(toDateTime(-1e300))', "dateDiff('month', toDateTime(-1e300), toDateTime(1e300))", 'round(1.5, 1e300)', 'substring(event, -9e18, 9e18)', 'properties.a[-1]', 'toUnixTimestamp64Milli(toDateTime(9e99))', 'toHour(toDateTime(-9e99))', 'intDiv(1, 0), 5 % 0, 1 / 0', "toDate('9999999-99-99')", 'sum(toFloat(properties.a)), max(properties.a), quantile(1e300)(properties.a)']
for q in ['', 'SELECT', '(' * 100_000, 'SELECT ' + '(' * 100_000 + '1', 'SELECT ' + '-' * 100_001 + '1', 'SELECT ' + 'NOT ' * 50_000 + '1', "SELECT '" + 'x' * 1_000_000, 'SELECT ' + 'if(1,' * 3000, 'SELECT 1 LIMIT 99999999999999999999 OFFSET 99999999999999999999', 'SELECT * FROM (' * 5000, "SELECT match('" + 'a' * 60 + "', '(a+)+b')"] + [f'SELECT {x} FROM events' for x in far]:
    t = time.time(); check('SQL: ' + q[:60], sql(q)[0], (200, 400)); t = time.time() - t
    if t > 2: check('it took ' + str(round(t, 1)) + ' s', 'slow', 'fast')
c = http.client.HTTPConnection('127.0.0.1', port); c.request('GET', '/login?key=key_odd'); cookie = c.getresponse().getheader('set-cookie').split(';')[0]
for path in ['/?range=all', '/?range=24h', '/events', '/people', '/person?id=someone', '/errors', '/replays', '/replay?id=s1', '/?f=%00%3D%ff&range=x', '/people?find=%25%5C_%27', '/sql?q=%ff&as=line', '/event?id=1&at=1e300', '/event?id=1&at=-9e18', '/person?id=' + 'x' * 5000, '/sql?as=number&q=SELECT+max(toFloat(properties.a))+FROM+events']:
    check('page ' + path[:50], ask(path, method='GET', Cookie=cookie)[0], (200, 404))
with open(f'/proc/{server.pid}/status') if os.path.exists('/proc') else os.popen(f'ps -o rss= -p {server.pid}') as f: text = f.read(); mb = int(re.search(r'VmRSS:\s+(\d+)' if 'VmRSS' in text else r'(\d+)', text)[1]) // 1024; print(f'memory at the end: {mb} MB')
server.terminate(); check_exit = server.wait(20); shutil.rmtree(folder); print('All fine.' if not failed else f'{failed} went wrong.'); sys.exit(bool(failed))
