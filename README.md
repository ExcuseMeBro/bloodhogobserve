# <img src="web/icon.svg" width="34" alt=""> Bloodstat

Product analytics in one file of 1.7 MB. It takes the events of the PostHog SDK that is already in your app, and shows who visits, what they click, what breaks, and a replay of how it broke. Written in [Blood](https://blood-lang.org).

[![Watch the film: Bloodstat, in blood](docs/play.jpg)](https://ogentoai.github.io/bloodstat/)

[Watch the film with sound](https://ogentoai.github.io/bloodstat/)

> **Bloodstat is new.** Version 0.1.0 came out on 31 December 2026, and Blood is still in early development. Let it count next to what you have for a while before you rely on it. Nobody from outside has checked its security yet, so keep secrets out of your events.

## Start

```sh
curl -fsSL https://raw.githubusercontent.com/ogentoai/bloodstat/main/install.sh | sh
./bloodstat demo
```

That opens a made-up shop for vampire hunters, with 300,000 events to look around in. It runs on Macs with Apple silicon and macOS 15, and on Linux with glibc 2.34, such as Ubuntu 22.04 and Debian 12, or newer. On Linux the file is 2 MB.

For your own app, run `./bloodstat`. It prints a link to your dashboard and a token. Then change two lines:

```diff
- posthog.init('phc_your_posthog_token', {
-   api_host: 'https://us.i.posthog.com',
+ posthog.init('phc_the_one_it_printed', {
+   api_host: 'https://stats.example.com',
    defaults: '2025-11-30',
  })
```

What your app already sends keeps working: page views, clicks, your own events, errors, web vitals, people who sign in, and recordings. On a server or in a mobile app, change the token and the host of that SDK in the same way. We tried posthog-js and posthog-node for real. The other SDKs send the same kind of requests, but we haven't tried them yet.

## Next to PostHog on your own server

The same machine, the same events and the same answers, on 31 December 2026. The machine had the 4 cores and 16 GB that PostHog asks for. [How we measured, and how you can](bench/README.md).

| | PostHog | Bloodstat |
|---|---:|---:|
| Download | 7.1 GB | 1.2 MB |
| Runs as | 50 containers | 1 process |
| Memory when nothing happens | 10.8 GB | 4 MB |
| Events a second, until you can count them | 1,100 | 570,000 |
| Ten questions about 10 million events | 20 s | 0.24 s |
| 10 million events on disk | 2.4 GB | 0.95 GB |

If you give each property that you ask about its own column, PostHog answers those ten questions in 2.1 s. It also does much more: feature flags, experiments, surveys, a data warehouse, and growing over many machines. If you use those, stay there. Bloodstat is for when you only need what is below.

## What it does

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/overview-dark.png"><img src="docs/overview.png" alt="The overview, with visitors per day as a pool of blood"></picture>

- **Overview:** visitors, page views, visits, how long they stay, and where they come from. Click on anything to filter by it.
- **Events:** everything as it comes in.
- **People:** what one person did, before and after signing in, and what your app told about them.
- **Replays:** watch a visit, and jump to the click or the error. What people type is hidden, unless you change that in the SDK.
- **Errors:** the same mistake is one line, however often it happens. Open one, and watch the visit it happened in.
- **SQL:** ask anything, and put the answer on the overview as a chart.
- **Agents:** a coding agent can ask questions, look into errors and add charts, through [MCP](#ask-it-things).

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/replay-dark.png"><img src="docs/replay.png" alt="A replay, with an error in it"></picture>

## What it doesn't do

Feature flags (apps that ask get an empty list), experiments, surveys, funnels, cohorts, heatmaps, source maps, alerts, and more than one project or user. It runs on one machine. Places come from the time zone of the browser, because it doesn't look up or keep IP addresses.

## On a server

```sh
./bloodstat --public --data /var/lib/bloodstat --keep 365
```

- `--public` lets it take connections from outside. Without it, only the same computer can reach it.
- `--keep 365` forgets events and recordings after a year. They are gone from every answer at once, and from the disk when everything in their file is that old, mostly within a day.
- Put something in front of it for HTTPS. With [Caddy](https://caddyserver.com) that is one line: `caddy reverse-proxy --from stats.example.com --to localhost:7777`. Then leave out `--public`.
- Set `BLOODSTAT_KEY` to choose the key to the dashboard yourself. The token of your app only lets it send events. The key lets you read them.
- Everything is in the data folder. To make a backup, stop it for a moment and copy the folder.

There is a [Dockerfile](Dockerfile) too: `docker build -t bloodstat . && docker run -p 7777:7777 -v bloodstat:/data bloodstat`

To bring events from somewhere else, `./bloodstat import FILE` reads PostHog's JSON, with an event or a batch on each line. Stop the server first. With `-` instead of a name it reads from another program: `zcat export.jsonl.gz | ./bloodstat import -`.

## Ask it things

In the terminal:

```sh
./bloodstat ask "SELECT properties.\$browser, uniq(person_id) FROM events GROUP BY 1 ORDER BY 2 DESC"
```

From a program, with the same address and SQL as PostHog's own API:

```sh
curl https://stats.example.com/api/projects/1/query/ -H "Authorization: Bearer key_…" \
  -d '{"query": {"kind": "HogQLQuery", "query": "SELECT event, count() FROM events GROUP BY event"}}'
```

From a coding agent. The page Set up has this line with your address and key in it:

```sh
claude mcp add --transport http bloodstat https://stats.example.com/mcp --header "Authorization: Bearer key_…"
```

The SQL is the part of PostHog's HogQL that questions about events need: the tables `events`, `sessions` and `persons`, `GROUP BY`, `HAVING`, and about a hundred functions such as `countIf`, `uniq`, `quantile(0.9)(x)`, `toStartOfDay` and `now() - INTERVAL 7 DAY`. A question can read from another one, as in `FROM (SELECT …)`. There are no joins, no `WITH`, and no `IN (SELECT …)`.

## How it works

- **Every property is a column.** A column keeps each different value once, and for every event a small number that says which one. So a question reads only the columns it needs, and works out `lower(browser)` once for each browser instead of once for each event.
- **A crash loses nothing.** A request goes into a log before the app hears "Ok". Once a second the log is put on the disk for good, so only a power cut can take the last second. [`crash.py`](bench/crash.py) kills it over and over while events pour in, and counts them. After 60,000 events a table becomes a file that never changes again.
- **An event that is sent twice counts once.** Phones lose their connection, and then the SDK sends the same events again. Bloodstat remembers the ids of the last 200,000 events or more.
- **People get a number.** When somebody signs in, their old number points to the new one, and the past needs no rewriting.
- **It has no parts to install.** The page, the font, the player for replays and the scripts that posthog-js loads are inside the program.

The code is in [`src`](src), about 9,000 lines with its tests. Start with [`store.blood`](src/store.blood) for how events are kept, and [`engine.blood`](src/engine.blood) for how questions are answered.

## Build it

You need [Blood](https://blood-lang.org) 0.0.28 and Clang 18 or newer. On a Mac, use the one from Homebrew: `export BLOOD_CC=$(brew --prefix llvm)/bin/clang`.

```sh
blood test
blood build -o bloodstat --opt z --lto full
```

If you change something in `web`, run `cd tools && npm install && node assets.mjs` first. The film is made by [`film`](film), drawing and sound included.

## Thanks

To [OpenHawk](https://github.com/every-app/openhawk), for the idea of keeping the PostHog SDK and changing two lines. To [Transfuse](https://github.com/s-kris/transfuse), for showing how small a program in Blood can be. And to [PostHog](https://github.com/PostHog/posthog), whose open-source SDK does the hard work in the browser. Bloodstat isn't made by PostHog.

[MIT](LICENSE), by [Ogento](https://ogento.ai). [What is in it from others](THIRD-PARTY-NOTICES.md).
