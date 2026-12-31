// Fetches what AI models cost from PostHog's open price list, and packs it into web/prices.txt. Run it now and then, and
// assets.mjs after it.
//
//   cd tools && node prices.mjs
//
// The version of PostHog that it takes is in package.json, and bench/costs.mjs compares with the code of that version.
// A model is a line `name|dollars for a million tokens|...`, in the order in which a tie is decided. Lines that start with a
// space are its other prices, and the line that starts with a comma says who asks which: `,openai,openai-flex 1`.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';

const version = JSON.parse(fs.readFileSync(new URL('package.json', import.meta.url))).posthog;
const rows = await (await fetch(`https://raw.githubusercontent.com/PostHog/posthog/${version}/nodejs/src/ingestion/pipelines/ai/costs/providers/llm-costs.json`)).json();
// In this order, and empty at the end if a model has none of them. The limit is in tokens, and the last two are for one time.
const fields = ['prompt_token', 'completion_token', 'cache_read_token', 'cache_write_token', 'cache_write_1h_token', 'long_context_threshold', 'long_context_prompt_token', 'long_context_completion_token', 'long_context_cache_read_token', 'long_context_cache_write_token', 'request', 'web_search'];
const whole = new Set(['long_context_threshold', 'request', 'web_search']);
const pack = cost => fields.map(f => cost[f] === undefined ? '' : String(whole.has(f) ? cost[f] : +(cost[f] * 1e6).toPrecision(9))).join('|').replace(/\|+$/, '');
// PostHog's own additions go before its list. A star says so.
const own = { 'gpt-4.5': '75|150', 'claude-2': '8|24', 'gemini-2.5-pro-preview:large': '2.5|15|0.25', 'gemini-2.5-pro-preview-tts': '1|20\n,google-ai-studio', 'gemini-3.1-flash-tts-preview': '1|20\n,google-ai-studio', 'gpt-image-2': '5|30|1.25', 'gpt-image-2-2026-04-21': '5|30|1.25', 'deepseek-v3-fireworks': '0.9|0.9', 'mistral-large-latest': '0.7|2.1|0.07', 'mistral-small-3.2': '0.1|0.3', 'text-embedding-3-small': '0.02|0', 'text-embedding-3-large': '0.13|0', 'text-embedding-ada-002': '0.1|0' };

const order = new Intl.Collator('en-US'), lines = Object.entries(own).map(([name, cost]) => `*${name}|${cost}`);
for (const { model, cost } of rows.filter(r => r.cost.default).sort((a, b) => order.compare(a.model, b.model) || (a.model < b.model ? -1 : 1))) {
  const prices = [pack(cost.default)], who = [];
  for (const [provider, c] of Object.entries(cost)) {
    if (provider === 'default') continue;
    const p = pack(c); let at = prices.indexOf(p);
    if (at < 0) at = prices.push(p) - 1;
    who.push(at ? `${provider} ${at}` : provider);
  }
  lines.push(`${model.toLowerCase()}|${prices[0]}`, ...prices.slice(1).map(p => ' ' + p)); if (who.length) lines.push(',' + who.join(','));
}
fs.writeFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '../web/prices.txt'), lines.join('\n') + '\n');
console.log(`${rows.length} models, ${lines.join('\n').length} bytes`);
