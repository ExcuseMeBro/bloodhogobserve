"""Plays Telegram, and sees that Bloodstat tells what is wrong once, also if Telegram is away or Bloodstat is killed in between:
python3 bench/alerts.py ./bloodstat"""
import atexit, http.client, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.parse
port, tg, folder, token = int(os.environ.get('PORT', 7884)), int(os.environ.get('PORT', 7884)) + 1, tempfile.mkdtemp(), '987654321:AAmade-up_token_for_this_test_only'
sent, mode, hits = [], ['ok'], []
class Telegram(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])) or '{}'); what = self.path.rsplit('/', 1)[1]; status, out = 200, {'ok': True, 'result': {}}; hits.append(what)
        if self.path != f'/bot{token}/{what}': status, out = 401, {'ok': False, 'description': 'Unauthorized'}
        elif what == 'getMe': out['result'] = {'id': 1, 'username': 'bench_bot'}
        elif what == 'getUpdates': out['result'] = [{'update_id': 1, 'message': {'chat': {'id': 77, 'first_name': 'Ada'}}}]
        elif mode[0] == 'broken': status, out = 502, None
        elif mode[0] == 'moved' and body['chat_id'] == 77: status, out = 400, {'ok': False, 'description': 'group chat was upgraded', 'parameters': {'migrate_to_chat_id': -10099}}
        else: sent.append((body['chat_id'], body['text']))
        data = json.dumps(out).encode() if out else b'<html>Bad Gateway'; self.send_response(status); self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
    def log_message(self, *a): pass
threading.Thread(target=http.server.ThreadingHTTPServer(('127.0.0.1', tg), Telegram).serve_forever, daemon=True).start()
def start():
    global server; server = subprocess.Popen([sys.argv[1], '--data', folder + '/data', '--port', str(port)], stdout=open(folder + '/out', 'a'), stderr=subprocess.STDOUT, env={**os.environ, 'BLOODSTAT_KEY': 'key_bench', 'BLOODSTAT_TELEGRAM': f'http://127.0.0.1:{tg}'})
    for _ in range(200):
        try: return ask('GET', '/health')
        except OSError: time.sleep(.05)
    sys.exit('It does not start: ' + open(folder + '/out').read())
def ask(method, path, body=None, **headers): c = http.client.HTTPConnection('127.0.0.1', port, timeout=20); c.request(method, path, body, headers); r = c.getresponse(); return r.status, r.read().decode(), r.getheader('Set-Cookie')
def press(path, **form): return ask('POST', path, urllib.parse.urlencode(form), Cookie=cookie)[0]
def until(what, seconds=45):
    end = time.time() + seconds
    while time.time() < end:
        if what(): return True
        time.sleep(.1)
    return False
bad = 0
def check(name, good, more=''):
    global bad; bad += not good; print('ok  ' if good else 'FAIL', name, '' if good else more)
atexit.register(lambda: (server.kill(), server.wait(), shutil.rmtree(folder, True))); start()
cookie = ask('GET', '/login?key=key_bench')[2].split(';')[0]; page = lambda: ask('GET', '/alerts', Cookie=cookie)[1]; site = re.search(r'phc_\w+', open(folder + '/out').read())[0]
press('/alerts', do='token', token=token[:-3] + 'bad'); check('a wrong token is refused', until(lambda: 'know this bot' in page(), 10))
press('/alerts', do='token', token=token); check('the bot has a name', until(lambda: '@bench_bot' in page(), 10)); check('a chat shows up', until(lambda: 'Ada' in page(), 15))
press('/alerts', do='chat', chat='77'); check('a first message arrives', until(lambda: sent, 10) and sent[0][0] == 77, sent)
mode[0] = 'broken'; press('/alert', do='save', name='Too many errors', what='errors', than='2', minutes='5')
ask('POST', '/batch/', json.dumps({'api_key': site, 'batch': [{'event': '$exception', 'distinct_id': 'ada', 'properties': {'$exception_list': [{'type': 'Oops', 'value': 'secret garlic'}]}} for _ in range(3)]}))
check('it notices', until(lambda: 'Bleeding' in page())); check('the page says that Telegram is away', until(lambda: '502' in page(), 15))
server.kill(); server.wait(); start(); mode[0] = 'moved'
check('the message arrives after a crash, in the group that moved', until(lambda: len(sent) > 1) and sent[1] == (-10099, sent[1][1]), sent)
check('with a number and a link, and nothing from the error itself', len(sent) > 1 and sent[1][1].startswith('🩸 Too many errors\n3 errors in your app, in the last 5 minutes. The limit is 2.\nhttp://127.0.0.1') and 'garlic' not in sent[1][1], sent)
before = time.time(); server.terminate(); server.wait(); check('it stops at once', time.time() - before < 5); start(); time.sleep(3); check('and nothing is told twice', len(sent) == 2, sent)
said = open(folder + '/out').read(); check('the token is in no message of the program', token not in said and token[:-3] not in said and token.split(':')[1][:12] not in said)
sys.exit(bad > 0)
