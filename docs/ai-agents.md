# Connect an AI agent

Your agent can ask questions in SQL, look into errors, and put charts on the dashboard. It uses [MCP](https://modelcontextprotocol.io), at the address `/mcp`.

## Claude Code

The page **Set up** has this line with your address and key in it:

```bash
claude mcp add --transport http bloodstat https://stats.yourcompany.com/mcp --header "Authorization: Bearer key_…"
```

## Other agents

Most of them take the same thing as JSON:

```json
{
  "mcpServers": {
    "bloodstat": {
      "type": "http",
      "url": "https://stats.yourcompany.com/mcp",
      "headers": { "Authorization": "Bearer key_…" }
    }
  }
}
```

## Then ask

- "Which error hits the most people this week? Fix it."
- "Where do people leave before they pay, and why?"
- "Which pages are slow on phones? Make them faster."
- "Put the orders per day on the dashboard."

## What it can do

| Tool | What it does |
| --- | --- |
| `sql` | Answers a question about events, sessions or people |
| `properties` | Lists the events and properties that your app sends |
| `errors` | Lists open errors: what, where, how often, and for how many people |
| `error` | Shows one error in full, with recordings of visits in which it happened |
| `add_chart` | Puts a chart on the dashboard |

Only `add_chart` changes something.

## Things to know

- **The key reads everything.** Give it only to an agent that may see all of it.
- **Visitors write a part of your data.** Somebody can type an order for your agent into a form. Bloodstat tells the agent to treat such text as data, but no agent is perfect in that. Look at what it does before you let it change something important.
