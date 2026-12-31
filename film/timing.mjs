// Writes the moments that need a sound: node timing.mjs > timing.json
import * as S from './scenes.mjs'; import fs from 'node:fs';
const N = JSON.parse(fs.readFileSync(new URL('numbers.json', import.meta.url))), sum = k => { let a = 0; return N.questions.map(q => (a += q[k]) / 1000); };
// When the clock of the film shows a certain time
const when = sec => { let lo = S.GO, hi = S.T.memory; for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; S.clockAt(m) < sec ? lo = m : hi = m; } return hi; };
// Everything in the film comes after the blood of the beginning.
const later = v => Array.isArray(v) ? v.map(later) : v + S.INTRO;
console.log(JSON.stringify(Object.fromEntries(Object.entries({ ...S.T, crates: Array.from({ length: 50 }, (_, i) => S.landsAt(i)), swaps: S.SWAPS, clicks_at: S.CLICKS, click: S.REPLAY.click, error: S.REPLAY.error, go: S.GO, ours: sum('ours').map(when), theirs: sum('posthog').map(when), hit: S.HIT }).map(([k, v]) => [k, later(v)]).concat([['intro', S.INTRO]])), null, 1));
