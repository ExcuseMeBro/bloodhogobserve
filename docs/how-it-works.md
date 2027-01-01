# How Bloodstat works

One program takes in the events, keeps them, answers questions about them, and draws the pages.

- **Every property is a column.** A column keeps each different value once, and for every event a small number that says which one. So a question reads only the columns it needs, and works out `lower(browser)` once for each browser instead of once for each event.
- **A crash loses nothing.** A request goes into a log before the app hears "Ok". Once a second the log is put on the disk for good, so only a power cut can take the last second. [`crash.py`](../bench/crash.py) kills the program over and over while events pour in, and counts them. After 60,000 events a table becomes a file that never changes again.
- **An event that is sent twice counts once.** Phones lose their connection, and then the SDK sends the same events again. Bloodstat remembers the ids of the last 200,000 events or more.
- **People get a number.** When somebody signs in, their old number points to the new one, and the past needs no rewriting.
- **A source map is read once,** when it comes in, and not with every error. It becomes a file in which a place can be found by reading a few hundred bytes.
- **It has no parts to install.** The pages, the font, the player for replays and the scripts that posthog-js loads are inside the program.

## What is in the folder

| | |
| --- | --- |
| `logs` | The newest events, as they came in |
| `parts` | Older events, in columns |
| `signals` | Logs, traces and metrics of your servers, with `logs` and `parts` of their own |
| `postgres` | Logs that still have to go to Postgres, if you [keep a copy there](postgres.md) |
| `people.ids`, `people.merges`, `sessions.ids` | Who is who |
| `replays` | Recordings, one file for each visit |
| `heat` | Where people clicked, moved and scrolled, one file for each day |
| `maps` | Source maps, one file for each script |
| `settings.json` | Your token, your key, your charts, and which errors are dealt with |
| `things.json` | Your flags, cohorts, experiments and surveys |
| `lists` | Who is in a fixed cohort, one file for each |
| `flags.kept` | What somebody was called before they signed in, for flags that stay the same |
| `seed`, `lock` | For Bloodstat itself: how it numbers people, and that the folder is in use |

## Where to start in the code

The code is in [`src`](../src), about 20,000 lines with its tests.

- [`ingest.blood`](../src/ingest.blood) reads what SDKs send.
- [`store.blood`](../src/store.blood) keeps the events.
- [`otlp.blood`](../src/otlp.blood) reads what OpenTelemetry sends, [`signals.blood`](../src/signals.blood) lets the same engine answer questions about it, and [`watch.blood`](../src/watch.blood) draws it.
- [`engine.blood`](../src/engine.blood) answers questions.
- [`heat.blood`](../src/heat.blood) keeps where people click, and [`heat.js`](../web/heat.js) draws it.
- [`maps.blood`](../src/maps.blood) and [`sourcemap.blood`](../src/sourcemap.blood) give errors the developer's own names.
- [`insights.blood`](../src/insights.blood) works out trends, funnels and retention.
- [`flags.blood`](../src/flags.blood) decides who gets a flag, and [`experiments.blood`](../src/experiments.blood) what came of it. [`crowd.blood`](../src/crowd.blood) knows in advance what flags need to know about people.
- [`prices.blood`](../src/prices.blood) works out what calls to AI models cost.
- [`told.blood`](../src/told.blood) knows what your app told about people and groups.
- [`postgres.blood`](../src/postgres.blood) reads the logs once more for the copy in Postgres.
- [`api.blood`](../src/api.blood) speaks PostHog's API.
- [`pages.blood`](../src/pages.blood) draws the dashboard.
