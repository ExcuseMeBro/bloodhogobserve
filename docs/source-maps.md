# Source maps

Your build tool makes your scripts small, so an error says `c (app-3f9a.js:1)`. With a source map it says `priceOf (src/pay.ts:6)`, and the page of the error shows your code around that line.

PostHog's own tools send the maps, without changes.

## Send them with every release

Let your build tool make source maps, for example with `esbuild --sourcemap`. Then do this after the build, and before you put the site online:

```bash
export HOG_HOST=https://stats.yourcompany.com
export HOG_PERSONAL_API_KEY=phx_key_…
export HOG_PROJECT_ID=1
npx hog@1.3.4 error-tracking process dist --kind js --delete-after
```

- **The key** is the one on the page **Set up**, with `phx_` in front of it, because the tool only takes keys that start like that.
- **`dist`** is the folder with your scripts. The tool puts an id in each script, so put these files online, and not the ones from before.
- **`--delete-after`** removes the maps from the folder. Otherwise everybody can read your code on your site.

The older tool works as well:

```bash
export POSTHOG_CLI_HOST=https://stats.yourcompany.com
export POSTHOG_CLI_API_KEY=phx_key_…
export POSTHOG_CLI_PROJECT_ID=1
npx @posthog/cli@0.20.3 sourcemap process --directory dist --delete-after
```

## What you get

- **The same mistake stays one error.** Bloodstat counts by your own names, so a new release with other small names doesn't make a new error.
- **Your code around every line,** on the page of the error, in the API (`context`), and in the tool `error` for your agent.
- **Code of others is marked.** What comes from `node_modules` doesn't count as your own.

Errors that came in before their map show the right place too, but they stay an error of their own. So send the maps first.

## Good to know

- **Only you see your code.** The maps are in the folder `maps`, and only somebody with your key can read or send them.
- **They go when nobody needs them.** With `--keep 365`, a map goes when no error used it for a year. Without `--keep` they stay.
- **Only JavaScript.** Maps of apps for phones are refused.
- **A map that can't be used** says why on the page of the error. A script and its map can be 64 MB together.
- **Releases aren't kept.** The tools can make them, but Bloodstat doesn't show them.
