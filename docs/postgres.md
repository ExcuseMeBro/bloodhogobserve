# Copy your events to Postgres

Bloodstat can keep a copy of your events in your own Postgres, to join them with your customers and orders, or to use them in another program. Flags, cohorts, experiments and surveys go with them. Recordings, heat and source maps stay in Bloodstat. The copy is off until you ask for it, and Bloodstat's own answers never need it.

## Switch it on

```bash
BLOODSTAT_POSTGRES='postgresql://user:password@db.example.com/stats' bloodstat
```

Bloodstat makes the tables, and a new event is there about a second later. With systemd, put that address in a file that only root can read, and name the file with `EnvironmentFile=`. `--postgres URL` works too, but then everybody on the computer can see the password.

- **It starts with what comes in now.** Older events aren't copied, except for the newest ones, which are still in the log.
- **From a file:** give `bloodstat import` the same address. Otherwise those events can be missing in Postgres.
- **One database for each Bloodstat.** A second one can't write in the tables of the first. If you start again with an empty folder, or put back a backup, use an empty database or first drop the tables that begin with `bloodstat_`. Bloodstat says so if you forget it.

## What is in it

| Table | What it has |
| --- | --- |
| `bloodstat_events` | Every event: `uuid`, `event`, `distinct_id`, `person_id`, `timestamp`, `properties` as JSON, and `received_at` |
| `bloodstat_merges` | Two numbers that turned out to be one person: `person_id` belongs to `belongs_to` |
| `bloodstat_things` | Your flags, cohorts, experiments, surveys and so on: `kind`, `id`, `body` as JSON, and `changed_at` |
| `bloodstat_cohort_members` | Who is in a fixed cohort: `cohort` and `distinct_id` |
| `bloodstat_settings` | Your settings and your public token. Your secret key is never copied |

A visitor gets a number, and somebody who signs in has one too. `bloodstat_merges` says that they are the same person, so count people like this:

```sql
SELECT date_trunc('day', timestamp) AS day, count(*) AS events,
       count(DISTINCT coalesce(belongs_to, person_id)) AS people
FROM bloodstat_events LEFT JOIN bloodstat_merges USING (person_id)
GROUP BY 1 ORDER BY 1;
```

## The connection

Bloodstat only talks to a Postgres that shows a valid certificate for its name, with TLS 1.3. On the same computer (`localhost`) it needs none.

- **Amazon RDS, Supabase and others with a certificate of their own:** download their certificate file, and add `?sslrootcert=/path/to/file.pem` to the address.
- **In a private network without certificates:** add `?sslmode=disable`. Then nothing is encrypted.
- **IPv6** doesn't work yet. The server needs an IPv4 address too.

There are four connections. Somebody who may read, write and delete in the tables, but not make them, is enough once the tables are there.

## When Postgres is away

Bloodstat goes on taking events, and says in its log why the copy waits. Then it tries again, also when Postgres says nothing for a minute.

- **What waits** is in the folder `postgres`. It has no limit, so keep an eye on the disk.
- **An event that Postgres refuses** goes to a file `postgres/rejected-…` with the reason, and the others go on. There are four of those files, of 64 MB at most.
- **Postgres can't keep a null or half an emoji** in a text. They become `�`.
- **`--keep` deletes old events from Bloodstat,** and not from Postgres.

To switch the copy off, leave out the address. What still waited stays in the folder `postgres`, and goes out when you switch it on again. Events that come in between can be missing.

After every change, [a script](../bench/postgres.py) kills Bloodstat and stops Postgres while events pour in, and compares both field by field.
