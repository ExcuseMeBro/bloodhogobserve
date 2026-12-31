# Connect an AI agent

Your agent can ask questions in SQL, look into errors, set flags, and read what experiments and surveys brought. It uses [MCP](https://modelcontextprotocol.io), at the address `/mcp`.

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
- "Put the new checkout behind a flag, and turn it on for 10% of the people."
- "What do people miss, according to the survey?"

## What it can do

| Tool | What it does |
| --- | --- |
| `sql` | Answers a question about events, sessions or people |
| `properties` | Lists the events and properties that your app sends |
| `errors` | Lists open errors: what, where, how often, and for how many people |
| `error` | Shows one error in full, with recordings of visits in which it happened |
| `add_chart` | Puts a chart on the dashboard |
| `flags` | Lists the flags, with who gets them |
| `set_flag` | Makes a flag, or changes one |
| `experiments` | Shows how the variants of each experiment do |
| `surveys` | Shows what people answered |

Only `add_chart` and `set_flag` change something.

## Things to know

- **The key reads everything, and changes flags.** Give it only to an agent that may do that.
- **Visitors write a part of your data.** Somebody can type an order for your agent into a form. Bloodstat tells the agent to treat such text as data, but no agent is perfect in that. Look at what it does before you let it change something important.
