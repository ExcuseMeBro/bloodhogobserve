# Use SQL and the API

Bloodstat's API uses the same addresses, the same questions and the same fields as PostHog's API. Use [PostHog's API reference](https://posthog.com/docs/api) for what is on this page.

Send your key with every request. It is on the page **Set up**, and starts with `key_`:

```bash
curl "https://stats.yourcompany.com/api/projects/1/events/?limit=10" -H "Authorization: Bearer key_…"
```

There is one project, so you can put any number in the place of the 1. `environments` works in the place of `projects`.

## SQL

```bash
curl https://stats.yourcompany.com/api/projects/1/query/ \
  -H "Authorization: Bearer key_…" \
  -d '{"query": {"kind": "HogQLQuery", "query": "SELECT event, count() AS total FROM events WHERE timestamp > now() - INTERVAL 7 DAY GROUP BY event ORDER BY total DESC LIMIT 10"}}'
```

Or in the terminal, without a server:

```bash
bloodstat ask "SELECT properties.\$browser, uniq(person_id) FROM events GROUP BY 1 ORDER BY 2 DESC"
```

The SQL is the part of PostHog's HogQL that questions about events need:

- **Tables:** `events`, `sessions` and `persons`. A question can also read from another one: `FROM (SELECT …)`.
- **Properties:** `properties.$browser`, `properties.basket.size`, and `person.properties.plan`.
- **Functions:** about a hundred, such as `countIf`, `uniq`, `argMax`, `quantile(0.9)(x)`, `toStartOfDay`, `dateDiff` and `now() - INTERVAL 7 DAY`.
- **Values:** `{"query": "… WHERE event = {name}", "values": {"name": "order paid"}}` puts a value in safely. A list goes with `IN {names}`.

## Addresses

All of them start with `/api/projects/1/`.

| Address | What you can do | What you can ask with |
| --- | --- | --- |
| `query/` | Ask in SQL (`POST`) | |
| `events/`, `events/{id}/` | Read | `event`, `distinct_id`, `person_id`, `after`, `before`, `properties`, `where`, `include_person` |
| `persons/`, `persons/{id}/` | Read | `distinct_id`, `email`, `search`, `properties` |
| `groups/`, `groups/find`, `groups_types/` | Read | `group_type_index`, `group_key`, `search` |
| `session_recordings/`, `session_recordings/{id}/`, `session_recordings/{id}/snapshots/` | Read | `distinct_ids`, `session_ids`, `date_from`, `date_to` |
| `heatmaps/`, and `/api/heatmap/` | Read [where people click](heatmaps.md#the-api) | `type`, `url_exact`, `url_pattern`, `date_from`, `date_to`, `viewport_width_min`, `viewport_width_max`, `aggregation` |
| `error_tracking/issues/`, `error_tracking/issues/{id}/` | Read, and change the `status` to `active`, `resolved` or `suppressed` (`PATCH`) | |
| `error_tracking/symbol_sets/bulk_check_upload` and what else PostHog's tools need | [Send source maps](source-maps.md) (`POST`) | |
| `insights/`, `insights/{id}/` | Read, make (`POST`), change (`PATCH`), delete (`DELETE`) | `search` |
| `dashboards/`, `dashboards/1/` | Read, with the numbers of every chart | |
| `event_definitions/`, `property_definitions/` | Read | `search` |

Lists come in pages. `limit` is 100 if you leave it out, and 1,000 at most. `next` has the address of the next page. Only `session_recordings/` works in another way, as in PostHog: if `has_next` is true, ask again with a higher `offset`.

For the project itself there are `/api/projects/`, `/api/projects/1/` and `/api/users/@me/`, with their main fields.

With [source maps](source-maps.md), the frames of an error have `resolved`, `source`, `line`, `column` and `resolved_name`. In the API they have the code around the line as well, in `context`.

In SQL, an error is `properties.$issue`. In the API that is the `fingerprint` of an issue, next to its `id`.

## Differences from PostHog

- **Not in Bloodstat:** feature flags (apps that ask get an empty list), experiments, surveys, funnels, retention, cohorts, actions, logs, alerts and the data warehouse.
- **Not yet:** deleting one person. With `--keep`, everything older than some days is deleted.
- **One of each:** one project, one key and one dashboard. The key reads everything, and has no scopes.
- **Charts are SQL.** `query/` and `insights/` take `HogQLQuery`, also inside a `DataVisualizationNode`. Other kinds, such as `TrendsQuery`, are refused with a reason.
- **Less SQL:** there are no joins, no `WITH`, and no `IN (SELECT …)`.
- **AI events** are kept with everything your app sends. The costs are only there if your app sends them, because Bloodstat has no price list.
- **No IP addresses.** Bloodstat doesn't note them or look them up. `$ip` and `$geoip_country_code` are only there if your app or an import sends them. `$timezone` says roughly where somebody is.
- **What Bloodstat doesn't know is `null`,** such as `active_seconds` of a recording and `assignee` of an error.
