# Heatmaps

The page **Heatmaps** shows where people click, rage-click, rest the mouse, and how far they scroll, in blood on the page itself.

With posthog-js there is nothing to set up. It starts sending by itself, because Bloodstat's settings say so. To leave it out on a site, start posthog-js there with `capture_heatmaps: false`.

- Pick a page from the list. The one with the most heat is first.
- Choose between computers and phones, and how many days.
- Point at something, or tap it, to see the number. A button counts as a whole.

## The page behind the blood

It comes from the newest recording in which that page was on a screen of about the same width. It stands in a frame in which no script can run. People have screens of all sizes, so Bloodstat lays the page out for each of the usual ones, looks what stood at the place of a click, and draws the click on that same thing.

If the page changed since somebody clicked, the blood is where the place would be now. Without a recording the page is empty, and says why. When a part of the page scrolls by itself, and not the page as a whole, only its first screen shows.

## What is kept

Every place takes about five bytes, in a file for each day in the folder `heat`. `--keep` deletes old days there too. Heat isn't an event: it doesn't count as a visitor or a visit, and doesn't show up in SQL.

Heat is kept for each page without what comes after the question mark. A page after `#/` counts as a page of its own.

Your token is on your website, so anybody can send heat. That is why there are limits: 32 MB for one day, 3,000 pages for one day once it is packed, and 1 GB for all days, after which the oldest day goes. An app that was offline can send heat of the last 7 days.

If the program is killed, the last second of heat may be gone. If it is stopped, nothing is.

## The API

`GET /api/heatmap/` and `GET /api/projects/1/heatmaps/` give the same answer as PostHog.

```bash
curl "https://stats.yourcompany.com/api/heatmap/?type=click&url_exact=https://yourcompany.com/pricing&date_from=-7d" -H "Authorization: Bearer key_…"
```

| Ask with | |
| --- | --- |
| `type` | `click` (if you leave it out), `rageclick`, `mousemove`, `scrolldepth` or `deadclick` |
| `url_exact`, `url_pattern` | One page, or all pages that fit a pattern |
| `date_from`, `date_to` | Days in UTC, such as `2026-12-31` or `-7d` |
| `viewport_width_min`, `viewport_width_max` | The width of the screen |
| `aggregation` | `total_count` or `unique_visitors` |
| `limit`, `offset`, `hide_zero_coordinates` | As in PostHog |

Differences from PostHog: addresses have no question mark, days are always in UTC, and there is no choice by cohort, event, test account or exact time. PostHog's list of the visits behind one place isn't here.
