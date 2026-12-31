"""Kills the server while events pour in, starts it again, and checks that every event it said yes to is there, once:
python3 bench/crash.py ./bloodstat [times]"""
import http.client, json, os, random, re, shutil, signal, subprocess, sys, tempfile, threading, time, uuid
port, folder, times = int(os.environ.get('PORT', 7873)), tempfile.mkdtemp(), int((sys.argv[2:] or [5])[0])
def start():
    p = subprocess.Popen([sys.argv[1], '--data', folder + '/data', '--port', str(port)], stdout=open(folder + '/out', 'w'), stderr=subprocess.STDOUT, env={**os.environ, 'BLOODSTAT_KEY': 'key_crash'})
    while True:
        try: c = http.client.HTTPConnection('127.0.0.1', port); c.request('GET', '/health'); c.getresponse().read(); return p
        except OSError:
            if p.poll() is not None: sys.exit('It does not start again: ' + open(folder + '/out').read())
            time.sleep(.02)
def sql(q): c = http.client.HTTPConnection('127.0.0.1', port); c.request('POST', '/api/projects/1/query/', json.dumps({'query': q}), {'Authorization': 'Bearer key_crash'}); return json.loads(c.getresponse().read())['results']
sent, yes, lock = 0, 0, threading.Lock(); accepted = []
def send(stop, token):
    global sent, yes; c = http.client.HTTPConnection('127.0.0.1', port)
    while not stop.is_set():
        batch = str(uuid.uuid4()); events = [{'uuid': str(uuid.uuid4()), 'event': 'e', 'distinct_id': f'p{random.randrange(500)}', 'properties': {'batch': batch, '$session_id': str(uuid.uuid4()), 'n': i, 'text': 'x' * random.randrange(200)}} for i in range(400)]
        with lock: sent += len(events)
        try:
            c.request('POST', '/batch/', json.dumps({'api_key': token, 'batch': events}))
            if c.getresponse().read() and True:
                with lock: yes += len(events); accepted.append(batch)
        except (OSError, http.client.HTTPException): return
for round in range(times):
    p = start(); token = re.search(r'phc_\w+', open(folder + '/out').read())[0]; stop = threading.Event()
    crew = [threading.Thread(target=send, args=(stop, token)) for _ in range(6)]; [t.start() for t in crew]
    time.sleep(random.uniform(.8, 2.2)); p.send_signal(signal.SIGKILL); p.wait(); stop.set(); [t.join() for t in crew]
p = start(); (n, ids), = sql('SELECT count(), uniq(uuid) FROM events'); found = dict(sql('SELECT properties.batch, count() FROM events GROUP BY 1 LIMIT 1000000'))
lost = [b for b in accepted if found.get(b) != 400]; torn = [b for b, k in found.items() if k != 400]
print(f'{times} crashes. {sent:,} events sent, {yes:,} accepted, {n:,} found. Accepted and lost: {len(lost)}. Counted twice: {n - ids}. Half a request: {len(torn)}.')
p.terminate(); p.wait(); shutil.rmtree(folder); sys.exit(bool(lost or torn or n != ids))
