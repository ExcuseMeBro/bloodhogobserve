# Flags, experiments and surveys

Your app keeps its PostHog SDK, so it already knows how to ask for flags and how to show a survey. You make them on the pages **Flags**, **Experiments** and **Surveys**, [over the API](api.md#addresses), or by asking [your agent](ai-agents.md).

## Flags

A flag turns something in your app on for some of the people, without a new release.

```js
if (posthog.isFeatureEnabled("new-checkout")) showNewCheckout();
```

- **Who gets it:** a part of the people, people with a certain property, everybody in a [cohort](funnels.md#cohorts), or whole companies and other groups.
- **Variants:** a flag can have several answers, which you read with `posthog.getFeatureFlag("button")`.
- **Values:** each answer can bring JSON along, for `posthog.getFeatureFlagPayload("button")`.
- **Always the same answer:** somebody who gets a flag today also gets it tomorrow. It is the answer that PostHog would give for the same key and the same rules.

What the form can't show, such as two groups of conditions, you can write there as PostHog's JSON.

On a server, give the SDK your key as `personalApiKey`. Then it fetches the rules now and then, and decides by itself without asking for each person.

<picture><source media="(prefers-color-scheme: dark)" srcset="flags-dark.png"><img src="flags.png" alt="The flags of the demo shop, with who gets each of them"></picture>

## Experiments

An experiment gives people different variants of something, and counts what they do next. It has a flag of its own.

1. Make one on the page **Experiments**. Say which variants there are, and what people should do more.
2. Put the lines it shows you in your app.
3. Press **Start**.

You can count how many people do something, how often they do it, or the sum of a property, such as the amount of their orders. Only what they do after they saw their variant counts. Who saw two variants doesn't count.

The page says how likely it is that a variant is better, and between which numbers the change is with 95% certainty. It says so once every variant has 50 people, of whom 5 did it and 5 didn't. When you know enough, give everybody the variant that won.

<picture><source media="(prefers-color-scheme: dark)" srcset="experiment-dark.png"><img src="experiment.png" alt="An experiment in which the short checkout does better"></picture>

## Surveys

A survey opens on your website by itself, in a small window, wherever posthog-js runs. You choose the questions, the pages, and for which flag. A question asks for their own words, a number from 0 to 10, one of five faces, or one or more of your choices.

Each answer leads to the person who gave it and, if there is one, to the recording of that visit.

<picture><source media="(prefers-color-scheme: dark)" srcset="survey-dark.png"><img src="survey.png" alt="The answers to a survey, with a score from 0 to 10"></picture>

## How we know that it's the same as PostHog

- [`flags.mjs`](../bench/flags.mjs) lets PostHog's own server SDK decide 48,000 times by itself, for 24 kinds of flags. Bloodstat gave the same answer each time.
- [`chances.py`](../bench/chances.py) makes 60 experiments. Bloodstat and PostHog's own statistics came to the same numbers for all of them.
- [`parity.mjs`](../bench/parity.mjs) makes a flag, an experiment and a survey, uses them in a real browser, and checks what came of it.

## Things to know

- **A change takes a moment.** A website has it on the next page, and a server SDK when it fetches the rules again. For flags, the people in a cohort are counted once a minute at most.
- **Not there:** experiments with ratios, percentiles or retention as a goal, experiments that change a page without code, holdouts, and a history of who changed what.
- **Turned off is off for everybody.** An app that asks for a flag that is off, or that isn't there, gets nothing.
