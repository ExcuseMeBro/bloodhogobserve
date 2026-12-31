# Run Bloodstat on a server

Bloodstat is one program that keeps everything in one folder. It needs no database, and a small machine is enough: ten questions about 10 million events take about 130 MB of memory. Funnels, retention and flags look at everybody one by one, so with very many people it needs more. With 400,000 people and 5 million events, it used 730 MB after a look at every page.

## 1. Install

```bash
curl -fsSL https://raw.githubusercontent.com/ogentoai/bloodstat/main/install.sh | sh
sudo mv bloodstat /usr/local/bin/
```

## 2. Keep it running

On Linux with systemd, give it a user and a folder of its own:

```bash
sudo useradd --system --home-dir /var/lib/bloodstat --create-home bloodstat
```

Put this in `/etc/systemd/system/bloodstat.service`:

```ini
[Service]
User=bloodstat
ExecStart=/usr/local/bin/bloodstat --data /var/lib/bloodstat --keep 365
Restart=always

[Install]
WantedBy=multi-user.target
```

Then start it, and read your key and your token:

```bash
sudo systemctl enable --now bloodstat
journalctl -u bloodstat
```

`--keep 365` forgets events, recordings and heat after a year, and source maps that no error needed for a year. They are gone from every answer at once, and from the disk when everything in their file is that old, mostly within a day. Leave it out to keep everything.

## 3. Put HTTPS in front

Bloodstat only listens to its own machine, on port 7777. With [Caddy](https://caddyserver.com), one line opens it to the world with a certificate:

```bash
caddy reverse-proxy --from stats.yourcompany.com --to localhost:7777
```

Now open `https://stats.yourcompany.com/login?key=key_…` with your key. If the program in front runs on another machine, start Bloodstat with `--public`.

## With Docker

```bash
docker build -t bloodstat https://github.com/ogentoai/bloodstat.git
docker run -d --restart always -p 127.0.0.1:7777:7777 -v bloodstat:/data bloodstat
```

## Copy events to Postgres

This is off by default. Give Bloodstat a connection URL in `BLOODSTAT_POSTGRES` to turn it on:

```bash
BLOODSTAT_POSTGRES='postgresql://user:password@db.example.com/bloodstat' bloodstat
BLOODSTAT_POSTGRES='postgresql://user:password@db.example.com/bloodstat' bloodstat import events.jsonl
```

With systemd, put the line `BLOODSTAT_POSTGRES=…` in a file that only root can read, and name it with `EnvironmentFile=`. `--postgres URL` works too, but everybody on the computer can read the arguments of a program, so Bloodstat warns when the URL in them has a password.

Without `sslmode` in the URL, Bloodstat only talks to a Postgres that shows a valid certificate for its name, as `sslmode=verify-full` does. Use the server's name, not its IP address. Postgres on the same computer (`localhost`, `127.0.0.1`, `::1` or a socket) needs no certificate. For a certificate that nobody signed, add `?sslmode=require`: the connection is still encrypted, but somebody in between could pretend to be the server.

Bloodstat's own files stay the source of truth. A worker copies each event it keeps. It makes this table and index if they aren't there:

```sql
CREATE TABLE bloodstat_events (
    uuid uuid primary key,
    event text not null,
    distinct_id text,
    person_id bigint, -- Bloodstat's own number for the person
    timestamp timestamptz not null,
    properties jsonb not null,
    received_at timestamptz not null
);
CREATE INDEX bloodstat_events_timestamp ON bloodstat_events (timestamp);
```

It also copies your public settings, things and fixed-cohort lists:

```sql
CREATE TABLE bloodstat_settings (
    id int primary key default 1 check (id = 1),
    body jsonb not null,
    changed_at timestamptz not null
);
CREATE TABLE bloodstat_things (
    kind text,
    id text,
    body jsonb not null,
    changed_at timestamptz,
    primary key (kind, id)
);
CREATE TABLE bloodstat_cohort_members (
    cohort text,
    distinct_id text,
    primary key (cohort, distinct_id)
);
```

Flags, cohorts and experiments use their number as `id`. Surveys use their UUID. A fixed-list member has one text `distinct_id`, just as it does in its list file. Saving any of them marks a version, not a wait for Postgres. One transaction copies the current state, deletes things that are gone, and replaces list membership. It also runs whenever the worker connects.

**Your secret `key_…` is never copied.** The public `phc_…` project token is in `bloodstat_settings`, because apps may show it to visitors.

The worker reads Bloodstat's own logs, away from the path that takes events. It writes batches with `COPY`, and inserts them with `ON CONFLICT (uuid) DO NOTHING`. So trying a batch again can't count an event twice. A closed log moves to the `postgres` folder until its copy is sent. The cursor there is saved only after Postgres commits.

A row that Postgres rejects goes in `postgres/rejected-N`, one file for each worker, with its error, and the worker carries on with the rows after it. A batch with a bad row is split in halves until the bad row is alone, so one bad row costs a few tries, not one for each row. Each file stops growing at 64 MB, because anyone can send events. The worker prints one line when this happens. A null, which Postgres can't keep in `text` or `jsonb`, becomes `U+FFFD` instead.

If Postgres is down, Bloodstat still takes events and tries again with a pause between tries. The logs waiting for Postgres grow without bound, so watch the free disk space. The waiting message says how many MB are waiting. `--keep` deletes old events from Bloodstat, but never deletes rows from Postgres or logs still waiting to be copied. Bloodstat doesn't print the password from the URL.

## The token and the key

| Starts with | What it is | Where you use it |
| --- | --- | --- |
| `phc_` | The token of your app. It is public, and can only send events | `posthog.init` in your app |
| `key_` | Your key. It reads everything, so keep it secret | The dashboard, the API and your agent |

Both are on the page **Set up**. To choose the key yourself, set `BLOODSTAT_KEY`.

## The time zone

Days begin at midnight where the server is. To choose another place, start Bloodstat with the time zone in `TZ`, such as `TZ=Europe/Amsterdam`. In the file for systemd that is the line `Environment=TZ=Europe/Amsterdam`.

## Backups and updates

- **Who can look inside:** only the user that runs it. Your key is in the data folder, so keep it that way.
- **Backup:** everything is in the data folder. Stop Bloodstat for a moment, and copy the folder.
- **Update:** run the install command again, put the new program in place of the old one, and restart it. The data stays as it is.
- **Back to an older version:** put the old program back. Version 0.2.0 doesn't know flags, cohorts, experiments and surveys, and leaves them alone. They are there again with the new version.

## More options

`bloodstat --help` shows them all.
