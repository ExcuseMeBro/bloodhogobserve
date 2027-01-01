<p align="center"><img src="docs/card.png" alt="BloodHog Observe: product analytics, logs, traces, metrics and alerts in Telegram, in one program of less than 5 MB"></p>

<h1 align="center">BloodHog Observe</h1>

<p align="center"><b>What people do in your app, what your servers do, and a message in Telegram when it goes wrong.</b><br>One program of less than 5 MB, written in <a href="https://blood-lang.org">Blood</a>. No database, no containers, no account.</p>

<p align="center">
<a href="https://github.com/ExcuseMeBro/bloodhogobserve/actions/workflows/build.yml"><img src="https://github.com/ExcuseMeBro/bloodhogobserve/actions/workflows/build.yml/badge.svg" alt="Build"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-9a7be0" alt="MIT license"></a>
<img src="https://img.shields.io/badge/program-%3C5%20MB-c8102e" alt="less than 5 MB">
<img src="https://img.shields.io/badge/OpenTelemetry-HTTP-068a72" alt="OpenTelemetry over HTTP">
</p>

<p align="center"><a href="#start">Start</a> · <a href="#what-you-get">What you get</a> · <a href="docs/alerts.md">Alerts</a> · <a href="docs/observability.md">Logs, traces, metrics</a> · <a href="docs/switch.md">Switch from PostHog</a> · <a href="#what-isnt-there">What isn't there</a></p>

---

Most teams run one tool for what visitors do and another for what servers do. When a payment fails, they search in both. Here the failed request, its logs and the person who was waiting are on one page.

- **Keep your SDKs.** Apps with a PostHog SDK change 2 lines. Servers with OpenTelemetry set 4 variables.
- **Ask anything in SQL,** in the browser, in the terminal, over the API, or from your coding agent through MCP.
- **It's yours.** Everything is in one folder on your own machine. Nothing leaves it, except the alerts you set up and a copy in your own Postgres if you want one.

## What you get

The pictures are of the program as it runs, with the made-up shop that `bloodstat demo` opens.

### From a failed payment to the person who was waiting

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/trace-dark.png"><img src="docs/trace.png" alt="A trace of a failed checkout: its steps in time, the error of the bank, its logs, and the visitor it was for"></picture>

### Alerts in Telegram

Errors, slow or failed requests, an event that stays away, or any number you can ask for in SQL. One message when it starts, one when it is over. [Set it up in a minute](docs/alerts.md)

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/alerts-dark.png"><img src="docs/alerts.png" alt="A list of alerts with what each of them counts now, next to the chat in Telegram that gets them"></picture>

### Logs, traces and metrics

From anything that speaks OpenTelemetry. [How to send them](docs/observability.md)

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/logs-dark.png"><img src="docs/logs.png" alt="Logs of two services, with how many lines there were in the last 24 hours"></picture>

<table><tr><td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/traces-dark.png"><img src="docs/traces.png" alt="Traces, with how often each kind of work failed and how long it took"></picture></td><td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/metrics-dark.png"><img src="docs/metrics.png" alt="A metric with a line for each service"></picture></td></tr></table>

### Product analytics

Visitors, funnels, retention, cohorts, heatmaps and replays of real visits. [Look around](docs/tour.md)

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/overview-dark.png"><img src="docs/overview.png" alt="The overview, with visitors per day as a pool of blood"></picture>

<table>
<tr><td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/funnels-dark.png"><img src="docs/funnels.png" alt="A funnel as five tubes of blood, from the first page to a paid order"></picture></td><td width="50%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/replay-dark.png"><img src="docs/replay.png" alt="A replay of a visit, paused at an error"></picture></td></tr>
<tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/heatmaps-dark.png"><img src="docs/heatmaps.png" alt="Clots of blood on the page, where people clicked"></picture></td><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/retention-dark.png"><img src="docs/retention.png" alt="How many people come back, week after week"></picture></td></tr>
</table>

### And the rest

<table>
<tr><td width="50%"><b>Errors</b>, with your own code from source maps<br><picture><source media="(prefers-color-scheme: dark)" srcset="docs/error-dark.png"><img src="docs/error.png" alt="An error with its stack trace"></picture></td><td width="50%"><b>Experiments</b>, flags and surveys<br><picture><source media="(prefers-color-scheme: dark)" srcset="docs/experiment-dark.png"><img src="docs/experiment.png" alt="An experiment with the chance that each variant is better"></picture></td></tr>
<tr><td><b>What your AI calls cost</b><br><picture><source media="(prefers-color-scheme: dark)" srcset="docs/ai-dark.png"><img src="docs/ai.png" alt="AI calls by model, with their cost"></picture></td><td><b>SQL</b>, and the answer as a chart<br><picture><source media="(prefers-color-scheme: dark)" srcset="docs/sql-dark.png"><img src="docs/sql.png" alt="A question in SQL with its answer as bars"></picture></td></tr>
</table>

## Start

You need [Blood](https://blood-lang.org) 0.0.28 and Clang 18 or newer. This is for a Mac with Homebrew. For Linux, see [the build guide](docs/build.md).

```bash
brew install llvm lld
curl -fsSLo install-blood.sh https://raw.githubusercontent.com/anomalyco/blood/v0.0.28/tools/install/install.sh
sh install-blood.sh --version 0.0.28 && export PATH="$HOME/.blood/bin:$PATH"

git clone https://github.com/ExcuseMeBro/bloodhogobserve.git && cd bloodhogobserve
export BLOOD_CC=$(brew --prefix llvm)/bin/clang
blood build -o bloodstat --opt z --lto full
./bloodstat demo
```

It prints a link. Open it to look around in a shop for vampire hunters, with 300,000 events and a day of logs, traces and metrics. To count your own, run `./bloodstat`. The program is called `bloodstat`, like the project it comes from.

**Your app,** with the PostHog SDK it has:

```diff
-posthog.init("phc_<your PostHog token>", {
-  api_host: "https://us.i.posthog.com",
+posthog.init("phc_<the token it prints>", {
+  api_host: "https://stats.yourcompany.com",
   defaults: "2025-11-30",
 });
```

**Your servers,** with OpenTelemetry. The page **Set up** has these with your own token:

```bash
OTEL_SERVICE_NAME=your-app
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://stats.yourcompany.com
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer%20phc_…"
```

**Your Telegram:** write `/newbot` to [@BotFather](https://t.me/BotFather), and paste the token on the page **Alerts**.

For a real website, follow the [server guide](docs/server.md).

## How we know that it works

- 149 tests, and [scripts](docs/build.md#check-it) that start the real program and try to break it.
- [OpenTelemetry's own library for Python](bench/otel.py) sends logs, traces and metrics. They are all there, also after a restart. Then come 9,000 broken requests.
- [A script plays Telegram](bench/alerts.py), goes away, and kills the program in between. The alert still arrives, once.
- [Another one](bench/crash.py) kills it while events pour in, and counts them afterwards.
- PostHog's own SDKs and code say what the right answer is for [what they send](bench/parity.mjs), [flags](bench/flags.mjs), [experiments](bench/chances.py) and [AI costs](bench/costs.mjs).

How fast it counts events next to PostHog was measured by the makers of Bloodstat, with version 0.1.0: ten questions about 10 million events took 0.24 s instead of 20 s. [How they measured](bench/README.md)

## What isn't there

> **This is new.** Blood is in early development, and nobody from outside has checked the security of this program. Let it run next to what you have for a while, and keep secrets out of your events and logs.

- **One machine, one project.** No cluster and no storage in S3. For terabytes of logs a day, use something like [OpenObserve](https://openobserve.ai).
- **No PromQL, and no OTLP over gRPC.** Use SQL and `http/protobuf`.
- **Alerts go to Telegram,** and nowhere else yet.
- **Memory:** after a million logs and a million spans sent in one go, it used about 1 GB.
- PostHog and Datadog do much more. [All differences from PostHog](docs/api.md#differences-from-posthog)

<details>
<summary><b>What works of PostHog's SDKs and API</b></summary>

<br>

Tested with posthog-js 1.468.0, posthog-node 6.15.0 and posthog-python 8.21.1.

| PostHog feature | Here |
| --- | --- |
| Custom events | 🩸&nbsp;Supported |
| Pageviews | 🩸&nbsp;Supported |
| Autocapture (clicks, link clicks, input changes, form submits, rage clicks) | 🩸&nbsp;Supported |
| Identifying people | 🩸&nbsp;Supported |
| Aliases | 🩸&nbsp;Supported |
| Person profiles | 🩸&nbsp;Supported |
| Groups | 🩸&nbsp;Supported |
| Session replay | 🩸&nbsp;Supported |
| Console logs in replays | 🩸&nbsp;Supported |
| Heatmaps (clicks, rage clicks, movement, scrolling) | 🩸&nbsp;Supported |
| [Feature flags](docs/flags.md) (shares, conditions, variants, values, local evaluation) | 🩸&nbsp;Supported |
| [Experiments](docs/flags.md#experiments) | 🩸&nbsp;Supported |
| [Surveys](docs/flags.md#surveys) | 🩸&nbsp;Supported |
| [Funnels](docs/funnels.md) | 🩸&nbsp;Supported |
| [Trends and retention](docs/funnels.md#retention) | 🩸&nbsp;Supported |
| [Cohorts](docs/funnels.md#cohorts) | 🩸&nbsp;Supported |
| Error tracking | 🩸&nbsp;Supported |
| Exception autocapture | 🩸&nbsp;Supported |
| [Source maps](docs/source-maps.md) | 🩸&nbsp;Supported |
| Web vitals | 🩸&nbsp;Supported |
| [AI events, with their costs](docs/ai-costs.md) | 🩸&nbsp;Supported |
| [Logs, traces and metrics](docs/observability.md) over OpenTelemetry (HTTP) | 🩸&nbsp;Supported |
| Dashboards | 🩸&nbsp;Supported |
| HogQL on events | 🩸&nbsp;Supported |
| HogQL on sessions | 🩸&nbsp;Supported |
| [Batch exports to Postgres](docs/postgres.md) | 🩸&nbsp;Supported |
| Agent tools (MCP) | 🩸&nbsp;Supported |
| Query API | 🩸&nbsp;Supported |
| Events API | 🩸&nbsp;Supported |
| Persons API | 🩸&nbsp;Supported |
| Groups API | 🩸&nbsp;Supported |
| Error tracking API | 🩸&nbsp;Supported |
| Session recordings API | 🩸&nbsp;Supported |
| Heatmaps API | 🩸&nbsp;Supported |
| Feature flags, cohorts, experiments and surveys API | 🩸&nbsp;Supported |
| Dashboards and insights API | 🩸&nbsp;Supported |
| Personal API keys | 🩸&nbsp;Supported |

The API uses the same addresses as [PostHog's](https://posthog.com/docs/api).

</details>

## Docs

| Your app | Your servers | Your data |
| --- | --- | --- |
| [Look around](docs/tour.md) | [Logs, traces and metrics](docs/observability.md) | [SQL and the API](docs/api.md) |
| [Funnels, retention and cohorts](docs/funnels.md) | [Alerts in Telegram](docs/alerts.md) | [Connect an AI agent](docs/ai-agents.md) |
| [Flags, experiments and surveys](docs/flags.md) | [Run it on a server](docs/server.md) | [A copy in your own Postgres](docs/postgres.md) |
| [Heatmaps](docs/heatmaps.md) | [Your own code in errors](docs/source-maps.md) | [How it works](docs/how-it-works.md) |
| [Switch from PostHog](docs/switch.md) | [What AI calls cost](docs/ai-costs.md) | [Build it yourself](docs/build.md) |

## Thanks

This is a fork of [**Bloodstat**](https://github.com/ogentoai/bloodstat) by [Ogento](https://ogento.ai). The analytics, the engine that keeps and counts everything, and the design are theirs. New here are the logs, traces and metrics, and the alerts. Want only the analytics? Use the original. It is smaller, and has ready-made downloads.

The hard work in the browser is done by [posthog-js](https://github.com/PostHog/posthog-js), whose scripts are inside the program under the Apache 2.0 license. See [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md). Keeping the SDK and changing 2 lines was the idea of [OpenHawk](https://github.com/every-app/openhawk).

This project isn't made by, or connected to, PostHog, Datadog, Telegram or Ogento.

## License

[MIT](LICENSE)
