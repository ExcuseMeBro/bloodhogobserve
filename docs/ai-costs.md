# What your AI calls cost

The page **AI** shows what your app spends on AI models: per day, per model and per person. It also shows how long calls take, which ones failed, and what was said.

<picture><source media="(prefers-color-scheme: dark)" srcset="ai-dark.png"><img src="ai.png" alt="What the assistant of the demo shop cost in 30 days"></picture>

## Send your calls

PostHog's library for AI wraps the client that you have, here the one of OpenAI:

```js
import OpenAI from 'openai'
import { PostHog } from 'posthog-node'
import { wrapOpenAI } from '@posthog/ai/openai'

const posthog = new PostHog('phc_<your Bloodstat token>', { host: 'https://stats.yourcompany.com' })
const openai = wrapOpenAI(new OpenAI({ apiKey }), { posthog })

await openai.responses.create({ model: 'gpt-5.1', input: 'Hello', posthogDistinctId: 'user-1' })
```

There is one for Anthropic, Gemini, LangChain and the Vercel AI SDK too, and for Python. [PostHog's guide](https://posthog.com/docs/ai-observability) has a page for each.

## Where the prices come from

Bloodstat has PostHog's open price list inside, with 806 models, and the same rules for finding a model and adding up its tokens. That includes reading from a cache, long texts that cost more, and other prices at other providers. [`costs.mjs`](../bench/costs.mjs) sends 12,000 calls through PostHog's own code and through Bloodstat. Both came to the same costs.

- If your app sends the costs itself, those count.
- If you pay other prices, send `$ai_input_token_price` and `$ai_output_token_price`, in dollars for one token.
- A model that isn't in the list has no costs. The page says how many calls that are.

New models come with a new version of Bloodstat. To add them yourself, put a newer commit of PostHog in `tools/package.json`, run `node prices.mjs` and `node assets.mjs` there, and [build it](build.md).

## Things to know

- Sound and pictures count at the price of text, unless your app sends the costs.
- What people and models say is kept with the call, as your app sent it. PostHog's library leaves it out if you start it with `privacyMode: true`.
- In SQL: `SELECT properties.$ai_model, sum(properties.$ai_total_cost_usd) FROM events GROUP BY 1`.
