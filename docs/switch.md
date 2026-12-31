# Switch from PostHog step by step

Let Bloodstat count next to PostHog first, and switch when the numbers agree.

## 1. Let both count

Start a second tracker next to the one you have. It needs a name, here `bloodstat`:

```js
posthog.init("phc_<your PostHog token>", {
  api_host: "https://us.i.posthog.com",
  defaults: "2025-11-30",
});
posthog.init("phc_<your Bloodstat token>", {
  api_host: "https://stats.yourcompany.com",
  defaults: "2025-11-30",
  disable_session_recording: true,
}, "bloodstat");
```

Page views, clicks and errors now go to both. Keep `disable_session_recording` there: only one tracker in a page can record, and without that line the recordings in PostHog stop.

Send your own events, and who somebody is, to both:

```js
posthog.capture("order paid", { amount: 12.5 });
posthog.bloodstat.capture("order paid", { amount: 12.5 });

posthog.identify("user-1", { plan: "pro" });
posthog.bloodstat.identify("user-1", { plan: "pro" });
```

## 2. Compare

The same SQL works in both. In PostHog, use the SQL editor. In Bloodstat, use the page **SQL**:

```sql
SELECT toDate(timestamp) AS day, count(), uniq(person_id)
FROM events
WHERE event = '$pageview' AND timestamp > now() - INTERVAL 7 DAY
GROUP BY day ORDER BY day
```

## 3. Switch, and keep your visitors

posthog-js remembers a visitor by your token. If you keep the token, returning visitors stay the same people:

1. Open **Set up** in Bloodstat, and add your PostHog token under the tokens that your app used before.
2. Take out the second tracker, and change only the address of the first:

```diff
 posthog.init("phc_<your PostHog token>", {
-  api_host: "https://us.i.posthog.com",
+  api_host: "https://stats.yourcompany.com",
   defaults: "2025-11-30",
 });
```

On a server, and in an app for phones, change `host` in the same way.

## 4. Bring what you have

Only bring what is older than step 1. From then on Bloodstat counted by itself, and the same page view has another id there than in PostHog, so it would count twice.

`bloodstat import` reads PostHog's JSON from a file, with an event or a batch on each line. Stop the server first. On a server that you set up [like this](server.md), that is:

```bash
sudo systemctl stop bloodstat
zcat events.jsonl.gz | sudo -u bloodstat bloodstat import - --data /var/lib/bloodstat
sudo systemctl start bloodstat
```

You can break an import off and start it again, and files can overlap: events that are there already are left out. If your events have no `uuid`, that only works with the same file.

## Things to know

- **Flags, cohorts, experiments and surveys** don't come along by themselves. Make them before you switch, or apps get no flags. You can send what PostHog's API gives you for one to the same address of Bloodstat. A flag with the same key and the same rules then goes to the same people, and a survey keeps its id, so its old answers fit.
- **Numbers change.** A cohort or a type of group is a number in the rules of a flag, and gets another one here. Make the cohorts first, and put their new numbers in the flags. After the flags come the experiments and surveys. A fixed cohort comes without its people, because those have other ids here.
- **What Bloodstat doesn't have** stops working when you switch. [All differences](api.md#differences-from-posthog)
- **Settings from PostHog's website** don't come along. What people type is hidden in recordings, unless you change that in the SDK.
- **Places** come from the time zone of the browser, because Bloodstat doesn't look up IP addresses.
