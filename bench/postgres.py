"""Copies events to a real Postgres while Bloodstat and Postgres are stopped in turn.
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

def bloodstat_count():
    return tuple(bloodstat_sql('SELECT count(), uniq(uuid) FROM events')[0])

def post_events(token, events):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    c.request('POST', '/batch/', json.dumps({'api_key': token, 'batch': events}))
    assert c.getresponse().status == 200

def api(method, path, body=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    c.request(method, '/api/projects/1/' + path, None if body is None else json.dumps(body), {'Authorization': 'Bearer key_postgres', 'Content-Type': 'application/json'})
    response = c.getresponse()
    raw = response.read()
    return response.status, json.loads(raw) if raw else None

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

def wait_copied(expected):
    for _ in range(int(os.environ.get('PG_WAIT', '600'))):
        try:
            rows = tuple(map(int, sql('SELECT count(*), count(DISTINCT uuid) FROM bloodstat_events').split('|')))
            if rows == (expected, expected): return rows
        except (subprocess.CalledProcessError, ValueError):
            pass
        time.sleep(.1)
    raise RuntimeError(f'Postgres has {sql("SELECT count(*), count(DISTINCT uuid) FROM bloodstat_events")}, expected {expected} twice')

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
    assert sql(f"WITH x AS (INSERT INTO bloodstat_events (uuid, event, person_id, timestamp, properties, received_at) VALUES ('{big}', 'big-person', 3000000000, now(), '{{}}', now()) RETURNING person_id) SELECT person_id FROM x") == '3000000000'
    assert sql(f"WITH x AS (DELETE FROM bloodstat_events WHERE uuid='{big}' RETURNING person_id) SELECT person_id FROM x") == '3000000000'

    # Settings, things and fixed lists keep up through changes, deletion and outages.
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
    assert re.search(r'waiting for Postgres \(\d+ MB waiting\)', output), 'the waiting line has no MB count'
    assert 'test-password' not in output, 'the Postgres password was printed'
    print(f'{sent:,} events sent, {yes:,} accepted through crashes and a Postgres outage. {expected:,} rows matched after import. Settings, things and fixed-list changes matched without the secret key. Rows after a poison row copied, the poison row rejected, and nulls in objects and group types copied.')
finally:
    stop_clean()
    if owned:
        subprocess.run(['docker', 'rm', '-f', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.rmtree(folder, ignore_errors=True)
