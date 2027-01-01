# Alerts in Telegram

An alert looks at a number every half minute. When the number goes over your limit, or under it, you get a message in Telegram with the number and a link to the page that shows it. You get one more when it is over.

<picture><source media="(prefers-color-scheme: dark)" srcset="alerts-dark.png"><img src="alerts.png" alt="A list of alerts, of which one is bleeding, next to the chat that gets them"></picture>

## Connect Telegram

1. Write `/newbot` to [@BotFather](https://t.me/BotFather) in Telegram. It gives you a token.
2. Open **Alerts**, paste the token, and press **Connect**.
3. Open your bot and press **Start**, or add it to a group. The chat shows up on the page. Press **Use**.

A first message arrives. For a channel, make the bot an administrator and type the @name of the channel.

## What an alert can look at

| What | The number |
| --- | --- |
| App errors | Errors that the PostHog SDK caught |
| Errors in logs | Lines with the level `ERROR` or `FATAL`, of one service or of all |
| Failed requests | How many failed, or what share of them. A share needs at least 10 requests |
| Slow requests | The time that 95% of the requests stay under |
| An event | How often it happened. With **less than**, you hear that nobody orders any more |
| SQL | The first value of any answer, about [events](api.md#sql) or about [logs, spans and metrics](observability.md#ask-about-them) |

```sql
SELECT max(value) FROM metrics WHERE name = 'queue.length' AND timestamp > now() - INTERVAL 5 MINUTE
```

## Good to know

- **One message, not fifty:** an alert is over when the number is fine for 5 minutes. No number, such as the time of requests when there are none, isn't fine: it goes on. If it goes up and down around the limit, that stays one alert. If several alerts go off together, they come in one message.
- **Nothing gets lost:** messages are on the disk until Telegram has taken them, up to 1,000. If Telegram is away or Bloodstat starts again, they are sent later. If the line breaks just when Telegram takes one, it can come twice.
- **After a start:** an alert about too little waits until Bloodstat has run for as long as the alert looks back. What it missed while it was off doesn't count.
- **What goes to Telegram:** the name of the alert, its number, the service or event, and a link. Text from your logs, errors and events stays here.
- **The token** is in `alerts.json` in the data folder. It is on no page, in no answer of the API, and not in the copy in Postgres.
- **If Bloodstat itself is down,** it can't tell you. Let something else look at `/health`.
- **A server for bots of your own:** put its address in `BLOODSTAT_TELEGRAM`, such as `http://localhost:8081`.
