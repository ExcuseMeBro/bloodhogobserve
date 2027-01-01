# Logs, traces and metrics

Bloodstat also takes what your servers say about themselves: their logs, how long their work took step by step, and what they measure. They come in over [OpenTelemetry](https://opentelemetry.io), so there is nothing of ours to put in your code. They are in the same program and the same folder as your events, and a trace knows which of your visitors was waiting for it.

To look around in made-up ones, run `bloodstat demo` in a new folder.

## Send them

Most apps with OpenTelemetry only need these variables. The page **Set up** has them with your own token and address:

```bash
OTEL_SERVICE_NAME=your-app
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://stats.yourcompany.com
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer%20phc_…"
```

An OpenTelemetry Collector sends here with its `otlphttp` exporter:

```yaml
exporters:
  otlphttp:
    endpoint: https://stats.yourcompany.com
    headers:
      Authorization: Bearer phc_…
```

The addresses are `/v1/logs`, `/v1/traces` and `/v1/metrics`. They take protobuf and JSON, with or without gzip. The token is the one that is in your web pages too, so somebody who has it can send, but not read.

## Look at them

- **Logs:** find lines by words, service and level. A line that belongs to a trace leads to it.
- **Traces:** how many requests came in, how many failed, how long they took, and for each trace its steps in time, its logs, and who it was for.
- **Metrics:** a line for each metric. A counter is shown as how fast it grows per second, also after a server has started again. A histogram is shown as its average. Split a metric by any attribute to get a line for each value, at most five.

To see who a trace was for, put its id in the event: `posthog.capture("checkout failed", { trace_id })`. Then the event leads to the trace, and the trace to the person.

## Hear about it

An [alert](alerts.md) looks at errors in logs, failed requests, slow requests or any question in SQL, and writes to you in Telegram.

## Ask about them

On the page **SQL**, with the [API](api.md#sql), in the terminal, and through [your coding agent](ai-agents.md):

```sql
SELECT http.route, count(), quantile(0.95)(duration_ms) AS slow
FROM spans
WHERE kind = 'server' AND timestamp > now() - INTERVAL 1 DAY
GROUP BY 1 ORDER BY slow DESC
```

| Table | Columns |
| --- | --- |
| `logs` | `timestamp`, `service`, `severity`, `body`, `name`, `trace_id`, `span_id`, `scope` |
| `spans` | `timestamp`, `service`, `name`, `kind`, `trace_id`, `span_id`, `parent_span_id`, `duration_ms`, `status` (`ok`, `error` or `unset`), `status_message`, `events`, `links`, `scope` |
| `metrics` | `timestamp`, `service`, `name`, `type` (`gauge`, `sum`, `counter`, `histogram` or `summary`), `unit`, `temporality`, `value`, or `count`, `sum`, `min`, `max`, `buckets` and `quantiles`, and `series` |

Every attribute is a column too, by its own name: `http.route`, or `resource.host.name` for one of the whole server. If an attribute has the name of a column above, it is `attributes.name`.

One question can read events, or logs, spans and metrics, but not both. Ask two, and compare them by `trace_id`.

## Good to know

- `--keep` counts for these as well as for events.
- A sender that gets no answer can send the same request again, and it counts once. As with events, Bloodstat remembers the ids of the last 200,000 records or more.
- One request may have 32 MB, and its records 128 MB after the attributes of the server are added to each. What is larger gets a 413.
- They aren't copied [to Postgres](postgres.md).
- Servers don't count as visitors, and nothing here changes the numbers about people.
- Logs often hold things that events don't, such as addresses and keys. Bloodstat keeps what you send as it is, so take secrets out before.

## What isn't there

There is no PromQL, and no OTLP over gRPC on port 4317, so choose `http/protobuf`. It runs on one machine and keeps its data on its own disk. If you need a cluster or storage in S3, use something like [OpenObserve](https://openobserve.ai).
