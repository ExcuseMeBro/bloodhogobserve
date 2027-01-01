"""Kills the server while events pour in, starts it again, and checks that every event it said yes to is there, once. The same goes
for the places that people clicked, except for those of the last second:
python3 bench/crash.py ./bloodstat [times]"""
import http.client, json, os, random, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time, uuid
port, folder, times = int(os.environ.get('PORT', 7873)), tempfile.mkdtemp(), int((sys.argv[2:] or [5])[0])
def start():
    p = subprocess.Popen([sys.argv[1], '--data', folder + '/data', '--port', str(port)], stdout=open(folder + '/out', 'w'), stderr=subprocess.STDOUT, env={**os.environ, 'BLOODSTAT_KEY': 'key_crash'})
    while True:
        try: c = http.client.HTTPConnection('127.0.0.1', port); c.request('GET', '/health'); c.getresponse().read(); return p
        except OSError:
            if p.poll() is not None: sys.exit('It does not start again: ' + open(folder + '/out').read())
            time.sleep(.02)
def sql(q): c = http.client.HTTPConnection('127.0.0.1', port); c.request('POST', '/api/projects/1/query/', json.dumps({'query': q}), {'Authorization': 'Bearer key_crash'}); return json.loads(c.getresponse().read())['results']
sent, yes, lock = 0, 0, threading.Lock(); accepted, clicks, clicked = [], 0, []
def send(stop, token):
    global sent, yes, clicks; c = http.client.HTTPConnection('127.0.0.1', port)
    while not stop.is_set():
        batch = str(uuid.uuid4()); events = [{'uuid': str(uuid.uuid4()), 'event': 'e', 'distinct_id': f'p{random.randrange(500)}', 'properties': {'batch': batch, '$session_id': str(uuid.uuid4()), 'n': i, 'text': 'x' * random.randrange(200)}} for i in range(400)]
        with lock: sent += len(events); clicks += 1; spot = clicks
        heat = {'uuid': str(uuid.uuid4()), 'event': '$$heatmap', 'distinct_id': 'p', 'properties': {'$viewport_width': 1600, '$viewport_height': 800, '$heatmap_data': {'https://a.example/': [{'x': 160, 'y': spot * 16, 'target_fixed': False, 'type': 'click'}]}}}
        try:
            c.request('POST', '/batch/', json.dumps({'api_key': token, 'batch': events + [heat]}))
            if c.getresponse().read() and True:
                with lock: yes += len(events); accepted.append(batch); clicked.append((time.time(), spot))
        except (OSError, http.client.HTTPException): return
for round in range(times):
    p = start(); token = re.search(r'phc_\w+', open(folder + '/out').read())[0]; stop = threading.Event()
    crew = [threading.Thread(target=send, args=(stop, token)) for _ in range(6)]; [t.start() for t in crew]
    time.sleep(random.uniform(1.4, 2.8)); killed = time.time(); p.send_signal(signal.SIGKILL); p.wait(); stop.set(); [t.join() for t in crew]
    clicked[:] = [(0, spot) for at, spot in clicked if at < killed - 1.1]
p = start(); (n, ids), = sql('SELECT count(), uniq(uuid) FROM events'); found = dict(sql('SELECT properties.batch, count() FROM events GROUP BY 1 LIMIT 1000000'))
c = http.client.HTTPConnection('127.0.0.1', port); c.request('GET', '/api/heatmap/?limit=0&date_from=-1d', headers={'Authorization': 'Bearer key_crash'}); heat = {r['pointer_y'] // 16: r['count'] for r in json.loads(c.getresponse().read())['results']}
gone = [s for _, s in clicked if s not in heat]; double = [s for s, n in heat.items() if n != 1]
lost = [b for b in accepted if found.get(b) != 400]; torn = [b for b, k in found.items() if k != 400]
print(f'{times} crashes. {sent:,} events sent, {yes:,} accepted, {n:,} found. Accepted and lost: {len(lost)}. Counted twice: {n - ids}. Half a request: {len(torn)}. {len(clicked):,} clicks older than a second, {len(gone)} lost, {len(double)} counted twice.')
p.terminate(); p.wait()
# Linux may keep the port of a killed program for a moment. The next one waits for it, but not forever.
def take():
    for _ in range(100):
        try: return socket.create_server(('127.0.0.1', port))
        except OSError: time.sleep(.05)
    sys.exit('FAIL: the port of a killed server stays taken')
def taken(seconds):
    with open(folder + '/out', 'w') as out, take():
        p = subprocess.Popen([sys.argv[1], '--data', folder + '/data', '--port', str(port)], stdout=out, stderr=subprocess.STDOUT)
        try: p.wait(seconds)
        except subprocess.TimeoutExpired: pass
    return p
p = taken(1.5); time.sleep(1); waits = p.poll() is None and 'is counting' in open(folder + '/out').read(); p.kill(); p.wait()
p = taken(20); says = p.poll() == 1 and 'Something else is using that port' in open(folder + '/out').read(); p.kill(); p.wait()
print(f'A port that is free a moment later: {"fine" if waits else "FAIL"}. A port that stays taken: {"fine" if says else "FAIL"}.')
shutil.rmtree(folder); sys.exit(not waits or not says or bool(lost or torn or n != ids or gone or double))
