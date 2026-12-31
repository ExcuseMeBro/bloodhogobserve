"""Copies everything to a real Postgres while Bloodstat and Postgres are stopped in turn, and compares what they have.
Locally this starts postgres:17 in Docker. CI can set BLOODSTAT_POSTGRES and
BLOODSTAT_POSTGRES_CONTAINER to a service container instead.
python3 bench/postgres.py ./bloodstat
"""
import http.client, json, os, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time, uuid

binary = os.path.abspath(sys.argv[1])
folder = tempfile.mkdtemp(prefix='bloodstat-postgres-')
port = int(os.environ.get('PORT', '7874'))
name = os.environ.get('BLOODSTAT_POSTGRES_CONTAINER', 'agent-bloodstat-postgres')
url = os.environ.get('BLOODSTAT_POSTGRES')
owned = not url
p = None

def run(*args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout

def sql(query):
    out = run('docker', 'exec', name, 'psql', '-U', 'postgres', '-d', 'bloodstat', '-tA', '-c', query)
    return out.strip()

def wait_postgres():
    for _ in range(300):
        try:
            if sql('SELECT 1') == '1': return
        except subprocess.CalledProcessError:
            pass
        time.sleep(.1)
    raise RuntimeError('Postgres did not start')

def start_postgres():
    global url
    if owned:
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            pg_port = s.getsockname()[1]
        run('docker', 'run', '-d', '--name', name, '-e', 'POSTGRES_PASSWORD=test-password', '-e', 'POSTGRES_DB=bloodstat', '-p', f'127.0.0.1:{pg_port}:5432', 'postgres:17')
        url = f'postgresql://postgres:test-password@127.0.0.1:{pg_port}/bloodstat?sslmode=disable'
    else:
        run('docker', 'start', name)
    wait_postgres()

def start():
    global p
    out = open(folder + '/out', 'a')
    p = subprocess.Popen([binary, '--data', folder + '/data', '--port', str(port), '--postgres', url], stdout=out, stderr=subprocess.STDOUT, env={**os.environ, 'BLOODSTAT_KEY': 'key_postgres'})
    for _ in range(500):
        try:
            c = http.client.HTTPConnection('127.0.0.1', port)
            c.request('GET', '/health')
            c.getresponse().read()
            return re.search(r'phc_\w+', open(folder + '/out').read())[0]
        except (OSError, TypeError):
            if p.poll() is not None: raise RuntimeError('Bloodstat did not start: ' + open(folder + '/out').read())
            time.sleep(.02)
    raise RuntimeError('Bloodstat did not become ready')

def stop_kill():
    global p
    p.send_signal(signal.SIGKILL)
    p.wait()
    p = None

def stop_clean():
    global p
    if p is not None:
        p.terminate()
        assert p.wait() == 0, 'Bloodstat did not stop cleanly'
        p = None

def bloodstat_sql(query):
    c = http.client.HTTPConnection('127.0.0.1', port)
    c.request('POST', '/api/projects/1/query/', json.dumps({'query': query}), {'Authorization': 'Bearer key_postgres'})
    return json.loads(c.getresponse().read())['results']

# How many events have the id of another one.
double = 0

def bloodstat_count():
    n, ids = bloodstat_sql('SELECT count(), uniq(uuid) FROM events')[0]
    return n, ids + double

def line(): return http.client.HTTPConnection('127.0.0.1', port, timeout=10)

def post_events(token, events, c=None):
    c = c or line()
    c.request('POST', '/batch/', json.dumps({'api_key': token, 'batch': events}))
    r = c.getresponse()
    r.read()
    assert r.status == 200

def api(method, path, body=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    c.request(method, '/api/projects/1/' + path, None if body is None else body if isinstance(body, str) else json.dumps(body), {'Authorization': 'Bearer key_postgres', 'Content-Type': 'application/json'})
    response = c.getresponse()
    raw = response.read()
    return response.status, json.loads(raw) if raw else None

PEOPLE = 'SELECT count(DISTINCT coalesce(belongs_to, person_id)) FROM bloodstat_events LEFT JOIN bloodstat_merges USING (person_id)'

def compare(what):
    """Every event that both have, field by field, and who is who."""
    ours = {(r[0], r[1], r[2]): r[3:] for r in bloodstat_sql(f"SELECT uuid, event, distinct_id, toUnixTimestamp64Milli(timestamp), properties FROM events WHERE {what} LIMIT 1000000")}
    theirs = {(r['u'], r['e'], r['d']): (r['t'], r['p']) for r in map(json.loads, sql(f"SELECT json_build_object('u', uuid, 'e', event, 'd', distinct_id, 't', (extract(epoch from timestamp) * 1000)::bigint, 'p', properties) FROM bloodstat_events WHERE {what}").splitlines())}
    assert ours.keys() == theirs.keys(), (what, len(ours), len(theirs), list(ours.keys() ^ theirs.keys())[:3])
    for key, (at, properties) in ours.items():
        properties = json.loads(properties) if isinstance(properties, str) else properties
        assert (at, properties) == theirs[key], (key, at, properties, theirs[key])
    mixed = "SELECT count(*) FROM (SELECT {0} FROM bloodstat_events GROUP BY 1 HAVING count(DISTINCT {1}) > 1) x"
    assert sql(mixed.format('person_id', 'distinct_id')) == '0', 'one number stands for two ids'
    assert sql(mixed.format('distinct_id', 'person_id')) == '0', 'one id has two numbers'
    wait_state(lambda: int(sql(PEOPLE)) == bloodstat_sql('SELECT uniq(person_id) FROM events')[0][0])
    return len(ours)

def stop_quickly(why):
    """Whatever Postgres does, the program has to stop."""
    global p
    began = time.time()
    p.terminate()
    assert p.wait(timeout=20) == 0 and time.time() - began < 8, f'stopping took {time.time() - began:.0f} s {why}'
    p = None

def wait_state(check):
    for _ in range(int(os.environ.get('PG_WAIT', '600'))):
        try:
            if check(): return
        except (subprocess.CalledProcessError, ValueError, IndexError):
            pass
        time.sleep(.1)
    raise RuntimeError('Postgres settings did not catch up: ' + open(folder + '/out').read() + '\n' + sql('SELECT kind, id, body FROM bloodstat_things') + '\n' + sql('SELECT cohort, distinct_id FROM bloodstat_cohort_members'))

sent = yes = 0
lock = threading.Lock()
def send(stop, token):
    global sent, yes
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    while not stop.is_set():
        events = []
        for i in range(50):
            event = {'event': 'no-uuid' if i % 10 == 0 else 'e', 'distinct_id': f'p{i % 20}', 'properties': {'i': i, 'text': 'x\t\\\n🩸'}}
            if i % 10 != 0: event['uuid'] = str(uuid.uuid4())
            events.append(event)
        with lock: sent += len(events)
        try:
            c.request('POST', '/batch/', json.dumps({'api_key': token, 'batch': events}))
            if c.getresponse().read() and True:
                with lock: yes += len(events)
        except (OSError, http.client.HTTPException):
            return

def pour(seconds, token):
    stop = threading.Event()
    crew = [threading.Thread(target=send, args=(stop, token)) for _ in range(4)]
    for t in crew: t.start()
    time.sleep(seconds)
    stop.set()
    for t in crew: t.join()

# How many events came in while the copy was off. Those are only in Bloodstat.
short = 0

def wait_copied(expected):
    expected -= short
    for _ in range(int(os.environ.get('PG_WAIT', '600'))):
        try:
            rows = tuple(map(int, sql('SELECT count(*), count(DISTINCT (uuid, event, distinct_id)) FROM bloodstat_events').split('|')))
            if rows == (expected, expected): return rows
        except (subprocess.CalledProcessError, ValueError):
            pass
        time.sleep(.1)
    raise RuntimeError(f'Postgres has {sql("SELECT count(*), count(DISTINCT (uuid, event, distinct_id)) FROM bloodstat_events")}, expected {expected} twice')

try:
    start_postgres()
    token = start()
    pour(1.5, token)
    stop_kill()

    token = start()
    pour(.5, token)
    run('docker', 'stop', '-t', '1', name)
    pour(1.0, token)
    run('docker', 'start', name)
    wait_postgres()
    pour(.5, token)
    stop_kill()

    token = start()
    pour(.5, token)
    for _ in range(600):
        if bloodstat_count() == (yes, yes): break
        time.sleep(.1)
    assert bloodstat_count() == (yes, yes), (bloodstat_count(), yes)
    wait_copied(yes)
    stop_clean()

    # An import reads the same logs and copies them before the command exits.
    imported = [{'uuid': str(uuid.uuid4()), 'event': 'imported', 'distinct_id': 'file', 'properties': {'n': n}} for n in range(5)]
    imported.append({'uuid': str(uuid.uuid4()), 'event': 'nul-event', 'distinct_id': 'file', 'properties': {'nul': 'a\0b'}})
    with open(folder + '/import.jsonl', 'w') as f:
        for event in imported: f.write(json.dumps(event) + '\n')
    run(binary, '--data', folder + '/data', 'import', folder + '/import.jsonl', '--postgres', url)
    expected = yes + len(imported)
    wait_copied(expected)
    token = start()
    assert bloodstat_count() == (expected, expected)
    assert sql("SELECT properties->>'nul' FROM bloodstat_events WHERE event='nul-event'") == 'a�b'
    ours = sorted(r[0] for r in bloodstat_sql("SELECT uuid FROM events WHERE event = 'no-uuid' LIMIT 1000000"))
    theirs = sql("SELECT uuid FROM bloodstat_events WHERE event='no-uuid' ORDER BY 1").splitlines()
    if ours != theirs:
        only_ours = sorted(set(ours) - set(theirs))
        only_theirs = sorted(set(theirs) - set(ours))
        raise AssertionError(f'UUIDs differ: Bloodstat {len(ours)}, Postgres {len(theirs)}, only Bloodstat {only_ours[:5]}, only Postgres {only_theirs[:5]}, first Bloodstat {ours[:3]}, first Postgres {theirs[:3]}')
    # The Blood unit test encodes person 3,000,000,000. Real Postgres must use a wide enough column for it.
    assert sql("SELECT data_type FROM information_schema.columns WHERE table_name='bloodstat_events' AND column_name='person_id'") == 'bigint'
    big = str(uuid.uuid4())
    assert sql(f"WITH x AS (INSERT INTO bloodstat_events (uuid, event, distinct_id, person_id, timestamp, properties, received_at) VALUES ('{big}', 'big-person', 'big', 3000000000, now(), '{{}}', now()) RETURNING person_id) SELECT person_id FROM x") == '3000000000'
    assert sql(f"WITH x AS (DELETE FROM bloodstat_events WHERE uuid='{big}' RETURNING person_id) SELECT person_id FROM x") == '3000000000'

    # What Postgres has is what Bloodstat has, for values of every kind.
    kinds = [1, -2.5, 0, 1e21, 12345678901234567890, True, False, None, '', 'x', 'tab\tnew\nline\\back"quote', '🩸 é', 'a' * 9000, [], {}, [1, 'a', None, {'b': [2]}], {'deep': 'é\\u0000'}, '\\N', '{"a":1}', '\r', ' ']
    odd = [{'uuid': str(uuid.uuid4()), 'event': f'kind {i % 7}\t\\', 'distinct_id': f'person\t{i % 5}\\', 'timestamp': f'2026-12-{1 + i % 28:02d}T{i % 24:02d}:30:{i % 60:02d}.{i % 1000:03d}+01:00', 'properties': {'value': v, 'key "x"\t': i, '$set': {'plan': v}}} for i, v in enumerate(kinds * 3)]
    # One id for two events, as a shop does that sends the id of the order with each of them.
    order = str(uuid.uuid4())
    odd += [{'uuid': order, 'event': 'kind order', 'distinct_id': 'a'}, {'uuid': order, 'event': 'kind paid', 'distinct_id': 'a'}, {'uuid': order, 'event': 'kind paid', 'distinct_id': 'long' * 1000}]
    # Two ids of one person, more than once, and then one more step.
    odd += [{'event': 'kind of person', 'distinct_id': f'anon{i}'} for i in range(40)] + [{'event': '$identify', 'distinct_id': f'user{i % 10}', 'properties': {'$anon_distinct_id': f'anon{i}'}} for i in range(40)]
    odd += [{'event': '$merge_dangerously', 'distinct_id': 'user0', 'properties': {'alias': 'user1'}}]
    post_events(token, odd)
    expected += len(odd)
    double = 2
    wait_copied(expected)
    assert compare("event LIKE 'kind%'") == len(odd) - 41

    # New people over many connections at once, right before the program stops, and in another order right after it:
    # nobody gets somebody else's number.
    def arrive(names):
        c = line()
        for i in range(0, len(names), 20): post_events(token, [{'event': 'kind crowd', 'distinct_id': name} for name in names[i:i + 20]], c)
    for turn in range(3):
        crowd = [f'crowd{i}' for i in range(turn * 1500, turn * 1500 + 3000)][::-1 if turn % 2 else 1]
        senders = [threading.Thread(target=arrive, args=(crowd[k::12],)) for k in range(12)]
        for t in senders: t.start()
        for t in senders: t.join()
        expected += len(crowd)
        wait_copied(expected)
        if turn == 1: stop_kill()
        else: stop_clean()
        token = start()
    compare("event = 'kind crowd'")

    # Killed while people sign in: a merge may only be there with numbers that can't change any more.
    for turn in range(4):
        door = threading.Barrier(12)
        halt = time.time() + 1.2 + turn * .25
        def sign_in(k):
            c = line()
            for i in range(1000):
                time.sleep(.03)
                try:
                    door.wait(5)
                    if time.time() > halt: door.abort()
                    post_events(token, [{'event': '$identify', 'distinct_id': f'member{turn}-{k}-{i}-{n}', 'properties': {'$anon_distinct_id': f'before{turn}-{k}-{i}-{n}'}} for n in range(20)] + [{'event': f'alone {turn}', 'distinct_id': f'alone{turn}-{k}-{i}-{n}'} for n in range(20)], c)
                except (OSError, http.client.HTTPException, AssertionError, threading.BrokenBarrierError):
                    door.abort()
                    return
        crew = [threading.Thread(target=sign_in, args=(k,)) for k in range(12)]
        for t in crew: t.start()
        time.sleep(1.2)
        stop_kill()
        for t in crew: t.join()
        token = start()
        expected = bloodstat_count()[0]
        wait_copied(expected)
        compare(f"event = 'alone {turn}'")

    # Postgres goes silent, and the program still takes events and stops when it has to.
    run('docker', 'pause', name)
    post_events(token, [{'event': 'silence', 'distinct_id': 'a'}])
    time.sleep(1.5)
    began = time.time()
    post_events(token, [{'event': 'silence', 'distinct_id': 'a'}])
    assert time.time() - began < 1, 'a silent Postgres holds up events'
    stop_quickly('because Postgres was silent')
    # Logs pile up while it is away, and go out while events keep coming.
    token = start()
    pour(1.5, token)
    run('docker', 'unpause', name)
    wait_postgres()
    stop_clean()
    for turn in range(2): token = start(); stop_kill()
    token = start()
    stop = threading.Event()
    def trickle():
        c = line()
        while not stop.is_set(): post_events(token, [{'event': 'trickle', 'distinct_id': 'a'}], c)
    beside = [threading.Thread(target=trickle) for _ in range(4)]
    for t in beside: t.start()
    logs = lambda: [n for n in os.listdir(folder + '/data/postgres') if n.endswith('.log')]
    for _ in range(300):
        if not logs(): break
        time.sleep(.1)
    left = logs()
    stop.set()
    for t in beside: t.join()
    assert not left, f'logs that wait never get their turn while events come in: {left}'
    expected = bloodstat_count()[0]
    wait_copied(expected)

    # Switched off while events still wait: they go out when it is switched on again.
    stop_clean()
    away, url = url, re.sub(r'@[^/]*/', '@127.0.0.1:1/', url)
    token = start()
    post_events(token, [{'event': 'waits', 'distinct_id': 'a'}] * 700)
    stop_clean()
    with open(folder + '/other.jsonl', 'w') as out: out.write(json.dumps({'event': 'from a file', 'distinct_id': 'a'}) + '\n')
    run(binary, '--data', folder + '/data', 'import', folder + '/other.jsonl')
    url = away
    token = start()
    wait_state(lambda: sql("SELECT count(*) FROM bloodstat_events WHERE event = 'waits'") == '700')
    time.sleep(1.5)
    short = 1 - int(sql("SELECT count(*) FROM bloodstat_events WHERE event = 'from a file'"))
    expected = bloodstat_count()[0]
    wait_copied(expected)

    # Not enough connections for all four workers: somebody has to say so.
    stop_clean()
    sql("CREATE ROLE few LOGIN PASSWORD 'few' CONNECTION LIMIT 2")
    sql('GRANT ALL ON ALL TABLES IN SCHEMA public TO few')
    url = re.sub('//[^@]*@', '//few:few@', url)
    token = start()
    for _ in range(100):
        if 'too many connections' in open(folder + '/out').read(): break
        time.sleep(.1)
    else: raise AssertionError('two workers can not connect, and nobody said so')
    stop_clean()
    url = away
    token = start()

    def says(what, since):
        for _ in range(150):
            if what in open(folder + '/out').read()[since:]: return
            time.sleep(.1)
        raise AssertionError(f'nobody said {what!r}: ' + open(folder + '/out').read()[since:])

    # A backup that is put back gives new people numbers that others have in Postgres already, so it can't go on with that copy.
    stop_clean()
    data = folder + '/data'
    shutil.copytree(data, folder + '/backup')
    token = start()
    post_events(token, [{'event': 'after the backup', 'distinct_id': f'later{i}'} for i in range(10)])
    expected += 10
    wait_copied(expected)
    stop_clean()
    os.rename(data, folder + '/newer')
    os.rename(folder + '/backup', data)
    since = os.path.getsize(folder + '/out')
    token = start()
    post_events(token, [{'event': 'after the backup', 'distinct_id': f'stranger{i}'} for i in range(20)])
    says('this folder is older than the copy', since)
    stop_clean()
    shutil.rmtree(data)
    os.rename(folder + '/newer', data)

    # A folder that can't be written: somebody has to say so, and what waited arrives after that.
    os.chmod(data + '/postgres', 0o500)
    since = os.path.getsize(folder + '/out')
    token = start()
    post_events(token, [{'event': 'locked out', 'distinct_id': 'a'}] * 20)
    says('ermission denied', since)
    stop_clean()
    os.chmod(data + '/postgres', 0o700)
    token = start()
    expected += 20
    wait_copied(expected)

    # Settings, things and fixed lists keep up through changes, deletion and outages.
    # A flag with half an emoji in it can't hold up the others.
    assert api('POST', 'feature_flags/', '{"key":"half","name":"cut \\ud83d","filters":{"groups":[{"properties":[],"rollout_percentage":25}]}}')[0] == 201
    wait_state(lambda: sql("SELECT count(*) FROM bloodstat_things WHERE body->>'name' = 'cut \ufffd'") == '1')
    half = json.loads(sql("SELECT json_agg(id) FROM bloodstat_things"))[0]
    assert api('DELETE', f'feature_flags/{half}/')[0] == 204
    post_events(token, [{'uuid': str(uuid.uuid4()), 'event': '$identify', 'distinct_id': f'member-{i}'} for i in range(3)])
    expected += 3
    wait_copied(expected)
    people = []
    for i in range(3):
        status, body = api('GET', f'persons/?distinct_id=member-{i}')
        assert status == 200 and len(body['results']) == 1
        people.append(body['results'][0]['uuid'])
    status, flag = api('POST', 'feature_flags/', {'key': 'copy-flag', 'name': 'First', 'active': True, 'filters': {'groups': [{'properties': [], 'rollout_percentage': 25}]}})
    assert status == 201
    status, cohort = api('POST', 'cohorts/', {'name': 'Copy fixed', 'is_static': True, '_create_static_person_ids': people[:2]})
    assert status == 201
    members = lambda: sql(f"SELECT string_agg(distinct_id, ',' ORDER BY distinct_id) FROM bloodstat_cohort_members WHERE cohort='{cohort['id']}'")
    wait_state(lambda: sql("SELECT body->>'name' FROM bloodstat_things WHERE kind='flag' AND id='$1'".replace('$1', str(flag['id']))) == 'First' and members() == 'member-0,member-1')
    assert sql("SELECT body->>'token' FROM bloodstat_settings WHERE id=1") == token
    assert sql("SELECT body ? 'key' FROM bloodstat_settings WHERE id=1") == 'f'

    run('docker', 'stop', '-t', '1', name)
    assert api('PATCH', f"feature_flags/{flag['id']}/", {'name': 'Second', 'filters': {'groups': [{'properties': [], 'rollout_percentage': 75}]}})[0] == 200
    assert api('PATCH', f"cohorts/{cohort['id']}/add_persons_to_static_cohort/", {'person_ids': [people[2]]})[0] == 200
    assert api('PATCH', f"cohorts/{cohort['id']}/remove_person_from_static_cohort/", {'person_id': people[0]})[0] == 200
    run('docker', 'start', name)
    wait_postgres()
    wait_state(lambda: sql("SELECT body->>'name' FROM bloodstat_things WHERE kind='flag' AND id='$1'".replace('$1', str(flag['id']))) == 'Second' and members() == 'member-1,member-2')

    run('docker', 'stop', '-t', '1', name)
    assert api('DELETE', f"feature_flags/{flag['id']}/")[0] == 204
    assert api('DELETE', f"cohorts/{cohort['id']}/")[0] == 204
    run('docker', 'start', name)
    wait_postgres()
    wait_state(lambda: sql('SELECT count(*) FROM bloodstat_things') == '0' and sql('SELECT count(*) FROM bloodstat_cohort_members') == '0')

    # A constraint makes one row bad on purpose. Rows after it must still arrive.
    sql("ALTER TABLE bloodstat_events ADD CONSTRAINT bloodstat_reject_poison CHECK (event <> 'poison')")
    bad = str(uuid.uuid4())
    after = [{'uuid': str(uuid.uuid4()), 'event': 'after-poison', 'distinct_id': 'file'} for _ in range(2)]
    # An object that holds an escaped null, and a group type with a null in it: neither may stop a copy.
    nul = [{'uuid': str(uuid.uuid4()), 'event': 'nul-object', 'distinct_id': 'file', 'properties': {'deep': {'a': 'x\u0000y', 'b': ['\\u0000 stays']}}},
           {'uuid': str(uuid.uuid4()), 'event': '$groupidentify', 'distinct_id': 'file', 'properties': {'$group_type': 'te\u0000am', '$group_key': 'k'}}]
    post_events(token, [{'uuid': bad, 'event': 'poison', 'distinct_id': 'file'}] + after + nul)
    wait_copied(expected + 4)
    assert bloodstat_count() == (expected + 5, expected + 5)
    assert sql("SELECT properties->'deep'->'b'->>0 FROM bloodstat_events WHERE event='nul-object'") == '\\u0000 stays'
    for _ in range(300):
        if sql("SELECT count(*) FROM bloodstat_settings WHERE body->'groups' ? 'te\ufffdam'") == '1': break
        time.sleep(.1)
    else:
        raise AssertionError('a group type with a null stopped the settings copy')
    assert sql("SELECT count(*) FROM bloodstat_events WHERE event='poison'") == '0'
    stop_clean()
    import glob
    rejected = ''.join(open(f).read() for f in glob.glob(folder + '/data/postgres/rejected-*'))
    assert bad in rejected and '23514' in rejected
    output = open(folder + '/out').read()
    assert re.search(r'The copy to Postgres waits, with \d+ MB to go: \S', output), 'nobody said that the copy waits, and why'
    # Another Bloodstat stays out of this copy, and so does a made-up shop.
    was = sql('SELECT count(*) FROM bloodstat_events') + sql("SELECT body->>'token' FROM bloodstat_settings")
    for more in (['--data', folder + '/other', '--postgres', url], ['demo', '--events', '1000', '--data', folder + '/demo']):
        with open(folder + '/second', 'w') as out:
            q = subprocess.Popen([binary, *more, '--port', str(port)], stdout=out, stderr=subprocess.STDOUT, env={**os.environ, 'BLOODSTAT_POSTGRES': url})
            for _ in range(600):
                try:
                    c = http.client.HTTPConnection('127.0.0.1', port)
                    c.request('GET', '/health')
                    c.getresponse().read()
                    break
                except OSError: time.sleep(.05)
            time.sleep(2.5)
            q.terminate()
            assert q.wait() == 0, open(folder + '/second').read()
        assert ('the copy of another Bloodstat' in open(folder + '/second').read()) == (more[0] != 'demo')
    assert was == sql('SELECT count(*) FROM bloodstat_events') + sql("SELECT body->>'token' FROM bloodstat_settings")
    assert 'test-password' not in output, 'the Postgres password was printed'
    print(f'{sent:,} events sent, {yes:,} accepted through crashes and a Postgres outage. {expected:,} rows matched after import. Values of every kind, people through restarts and merges, settings, things and fixed lists matched, without the secret key. It stopped while Postgres was silent, and a backlog went out while events kept coming. Rows after a poison row copied, the poison row rejected, and nulls in objects and group types copied.')
finally:
    if p is not None:
        p.kill()
        p.wait()
    if owned:
        subprocess.run(['docker', 'rm', '-f', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.rmtree(folder, ignore_errors=True)
