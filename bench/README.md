# How we measured

On 31 December 2026, on one machine: a virtual machine with 4 cores of an Apple M1 Max, 16 GB of memory and Ubuntu 24.04. That is what [PostHog asks for](https://posthog.com/docs/self-host). PostHog was its own hobby installation, at commit `91bf421c3992`, with every setting as it comes. Bloodstat was version 0.1.0, built with Blood 0.0.28. While PostHog was measured, Bloodstat was doing nothing. While Bloodstat was measured, PostHog was stopped, because it uses a quarter of a core even when it does nothing.

| | PostHog | Bloodstat |
|---|---:|---:|
| Download, compressed | 7.1 GB in 31 images | 1.2 MB |
| Runs as | 50 containers | 1 process |
| Memory, new and with nothing to do | 10.8 GB | 3.5 MB |
| Memory with 10 million events, after the questions | – | 134 MB |
| Events a second, until they can be counted | 1,100 | 570,000 |
| Ten questions about 10 million events | 19.96 s | 0.24 s |
| 10 million events on disk | 2.4 GB | 0.95 GB |

We measured version 0.1.0. Versions 0.2.0, 0.3.0 and 0.4.0 are as fast. On a Mac with an M1 Max, each of them takes less than 40 ms for the ten questions about a million events, and gets those events in at 900,000 a second. The program grew: the download is now 2 MB.

## The ten questions

The same 10,015,100 made-up events were in both: a web shop during 60 days, with every property that posthog-js sends. Both got the same SQL through the same address, `POST /api/projects/1/query/`. This is the middle one of 15 answers, or of 3 to 5 for slow ones. [`same.mjs`](same.mjs) checks that all answers are the same. The only difference is the percentile, which PostHog estimates from a sample.

| | PostHog | with a column for each property | Bloodstat |
|---|---:|---:|---:|
| Events by name | 87 ms | 88 ms | 13 ms |
| Page views per day | 110 ms | 113 ms | 13 ms |
| Visitors per day | 252 ms | 249 ms | 50 ms |
| Visitors in 30 days | 280 ms | 279 ms | 13 ms |
| Top pages | 3,376 ms | 334 ms | 30 ms |
| Top sources | 7,788 ms | 523 ms | 35 ms |
| Browsers per week | 6,693 ms | 231 ms | 19 ms |
| Revenue per day | 187 ms | 80 ms | 13 ms |
| Page speed, 75th percentile | 1,067 ms | 91 ms | 54 ms |
| Newest events | 120 ms | 120 ms | 1 ms |
| **All ten** | **19,960 ms** | **2,108 ms** | **240 ms** |

The middle column is PostHog after `manage.py materialize_columns` for the five properties in these questions. PostHog can do that by itself for properties that make questions slow, some time after it has seen them. Bloodstat keeps every property in a column of its own from the start.

PostHog's pipeline would need two and a half hours for ten million events. So we put them straight into its table, `sharded_events`, the way its pipeline writes them, and left out the copy of the person that it adds to every event.

## Taking in events

[`flood.go`](flood.go) sends zipped batches as an SDK does, over 32 connections, and then asks until every event can be counted. It ran on the same four cores. PostHog said yes to 30,000 events a second and puts them in a queue. They could be counted at 1,100 a second. Its part for errors was too busy for 158 of the 222 errors in the test, so we counted until the other 49,563 events were there. Bloodstat got a million events three times, each time in a new folder: 313,000 a second when the file with events still had to come from the disk, and then 570,000 and 574,000.

## Do it yourself

```sh
./bloodstat demo --print --events 1000000 > events.jsonl     # the made-up events, as an SDK sends them
./bloodstat import events.jsonl && BLOODSTAT_KEY=key ./bloodstat &

node bench/questions.mjs http://localhost:7777 key 1 15 bloodstat.json
node bench/questions.mjs https://your-posthog phx_your_key 1 15 posthog.json
node bench/same.mjs bloodstat.json posthog.json

go run bench/flood.go -url http://localhost:7777 -token phc_… -key key -file events.jsonl
python3 bench/download.py amd64
```

Our own results, with every answer, are in [`results`](results).
