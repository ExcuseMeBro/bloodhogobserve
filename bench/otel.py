"""Sends traces, logs and metrics with OpenTelemetry's own library for Python, asks for them, and then sends thousands of broken
requests: uv run --with "opentelemetry-sdk>=1.46" --with opentelemetry-exporter-otlp-proto-http python3 bench/otel.py ./bloodstat"""
import atexit, gzip, http.client, json, os, random, re, shutil, subprocess, sys, tempfile, time
from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http import Compression
from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.logs import SeverityNumber
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
port, folder = int(os.environ.get('PORT', 7882)), tempfile.mkdtemp(); base = f'http://127.0.0.1:{port}'
def start():
    global server; server = subprocess.Popen([sys.argv[1], '--data', folder + '/data', '--port', str(port)], stdout=open(folder + '/out', 'w'), stderr=subprocess.STDOUT, env={**os.environ, 'BLOODSTAT_KEY': 'key_otel'})
    for _ in range(200):
        try: return ask('GET', '/health')
        except OSError: time.sleep(.05)
    sys.exit('It does not start: ' + open(folder + '/out').read())
def ask(method, path, body=None, **headers): c = http.client.HTTPConnection('127.0.0.1', port, timeout=20); c.request(method, path, body, {k.replace('_', '-'): v for k, v in headers.items()}); r = c.getresponse(); return r.status, r.read()
def sql(q): s, b = ask('POST', '/api/projects/1/query/', json.dumps({'query': q}), Authorization='Bearer key_otel'); return json.loads(b).get('results', b)
bad = 0
def check(name, got, want):
    global bad; bad += got != want; print('ok  ' if got == want else 'FAIL', name, '' if got == want else f'{got!r:.300} instead of {want!r}')
atexit.register(lambda: (server.kill(), server.wait(), shutil.rmtree(folder, True))); start()
token = re.search(r'phc_\w+', open(folder + '/out').read())[0]
os.environ.update(OTEL_EXPORTER_OTLP_ENDPOINT=base, OTEL_EXPORTER_OTLP_HEADERS=f'Authorization=Bearer%20{token}')

# --- What an app does, with the variables that the page Set up gives
where = Resource.create({'service.name': 'bench', 'deployment.environment.name': 'try'})
spans = TracerProvider(resource=where); spans.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(compression=Compression.Gzip)))
logs = LoggerProvider(resource=where); logs.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
meters = MeterProvider(resource=where, metric_readers=[PeriodicExportingMetricReader(OTLPMetricExporter(), 3_600_000)])
log = logs.get_logger("app")
tracer, meter = spans.get_tracer('bench'), meters.get_meter('bench'); count, took, heat = meter.create_counter('jobs', '1'), meter.create_histogram('job.time', 'ms'), meter.create_gauge('heat', 'Cel')
ids = []
for i in range(1000):
    with tracer.start_as_current_span('job', attributes={'n': i, 'job.kind': 'even' if i % 2 == 0 else 'odd'}) as top:
        ids.append(format(top.get_span_context().trace_id, '032x'))
        with tracer.start_as_current_span('step'): log.emit(severity_number=SeverityNumber.WARN, body=f'job {i} is slow') if i % 10 == 0 else log.emit(severity_number=SeverityNumber.INFO, body=f'job {i}')
        if i % 100 == 0: top.record_exception(ValueError('no')); top.set_status(trace.Status(trace.StatusCode.ERROR, 'no'))
        count.add(2, {'room': 'crypt'}); took.record(i % 7, {'room': 'crypt'}); heat.set(i)
for p in (spans, logs, meters): check(f'{type(p).__name__} sent everything', p.force_flush(), True)
def whole(when):
    check(f'spans {when}', sql("SELECT count(), uniq(trace_id), countIf(status = 'error'), countIf(job.kind = 'odd') FROM spans WHERE service = 'bench'"), [[2000, 1000, 10, 500]])
    check(f'logs {when}', sql("SELECT severity, count() FROM logs GROUP BY severity ORDER BY severity"), [['INFO', 900], ['WARN', 100]])
    check(f'a log knows its trace {when}', sql("SELECT trace_id, service FROM logs WHERE body = 'job 70 is slow'"), [[ids[70], 'bench']])
    check(f'metrics {when}', sql("SELECT name, type, value, count, sum FROM metrics ORDER BY name"), [['heat', 'gauge', 999, None, None], ['job.time', 'histogram', None, 1000, sum(i % 7 for i in range(1000))], ['jobs', 'counter', 2000, None, None]])
    check(f'servers are not visitors {when}', sql('SELECT count() FROM events'), [[0]])
whole('arrived'); server.terminate(); server.wait(); start(); whole('after a restart')

# --- What nobody should send
from opentelemetry.exporter.otlp.proto.common.trace_encoder import encode_spans
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
kept = InMemorySpanExporter(); other = TracerProvider(resource=where); other.add_span_processor(SimpleSpanProcessor(kept))
with other.get_tracer('x').start_as_current_span('a', attributes={'l': ['a', 'b'], 'd': 1.5, 'b': True, 'i': -7}) as s: s.add_event('e', {'x': 1})
good, dice, seen = encode_spans(kept.get_finished_spans()).SerializeToString(), random.Random(7), {}
head = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/x-protobuf'}; c = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
def throw(path, body, **more):
    try: c.request('POST', path, body, {**head, **{k.replace('_', '-'): v for k, v in more.items()}}); r = c.getresponse(); r.read(); s = r.status
    except (OSError, http.client.HTTPException) as e: c.close(); s = type(e).__name__
    seen[s] = seen.get(s, 0) + 1
for i in range(9000):
    b = bytearray(good)
    for _ in range(dice.randrange(1, 5)):
        b = b or bytearray(good); at = dice.randrange(len(b)); how = dice.randrange(4)
        if how == 0: b[at] = dice.randrange(256)
        elif how == 1: del b[at:at + dice.randrange(1, 9)]
        elif how == 2: b[at:at] = bytes(dice.choices((0, 1, 10, 18, 127, 128, 255), k=dice.randrange(1, 12)))
        else: b = b[:at + 1]
    throw(('/v1/traces', '/v1/logs', '/v1/metrics')[i % 3], bytes(b), **({'Content_Encoding': 'gzip'} if i % 9 == 0 else {}))
nested = b'\x0a\x01x'
for _ in range(20000): nested = b'\x2a' + (lambda n: bytes([n & 127 | 128, n >> 7 & 127 | 128, n >> 14 & 127 | 128, n >> 21]))(len(nested)) + nested if len(nested) < 300_000 else nested
throw('/v1/logs', nested); throw('/v1/traces', gzip.compress(bytes(200 << 20)), Content_Encoding='gzip'); throw('/v1/traces', gzip.compress(good)[:-9], Content_Encoding='gzip')
big = b'{"resourceLogs":[{"resource":{"attributes":[{"key":"k","value":{"stringValue":"' + b'x' * 8_000_000 + b'"}}]},"scopeLogs":[{"logRecords":[' + b'{},' * 999_999 + b'{}]}]}]}'
throw('/v1/logs', big, Content_Type='application/json'); check('a small request that would become 8 TB is refused', seen.get(413), 1)
def field(n, inside):
    size, out = len(inside), b''
    while size > 127: out += bytes([size & 127 | 128]); size >>= 7
    return bytes([n << 3 | 2]) + out + bytes([size]) + inside
memory = lambda: int(subprocess.check_output(['ps', '-o', 'rss=', '-p', str(server.pid)])) // 1024
had = memory(); throw('/v1/metrics', gzip.compress(field(1, field(2, field(2, field(1, b'h') + field(10, field(1, field(8, field(2, bytes(39_000_000))))))))), Content_Encoding='gzip'); check('39 million buckets in 38 KB are refused', seen.get(413), 2); check('and take no memory to speak of', memory() - had < 200, True)
throw('/v1/logs', b'{"resourceLogs":' + b'[' * 200_000, Content_Type='application/json')
print('     answers to broken requests:', seen); check('broken requests get an answer, never an error of ours', set(seen) <= {200, 400, 413}, True); check('it still runs', server.poll(), None); check('and answers', sql("SELECT count() FROM logs WHERE service = 'bench'")[0][0] >= 1000, True)
print('All fine.' if not bad else f'{bad} wrong'); sys.exit(bad > 0)
