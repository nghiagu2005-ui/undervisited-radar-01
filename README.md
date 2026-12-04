# undervisited-radar-01

[![make.fun · Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/nghiagu2005-ui/undervisited-radar-01/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/nghiagu2005-ui/undervisited-radar-01/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A breakout forecaster in a single Python file (standard library only). For each snapshot it projects every eligible game (under 25,000 visits) 30 days ahead and lists the games most likely to pass 100,000 visits, surest first, at most ten.

## How it works

- A log-linear fit over each game's active days gives its current level and growth slope; the slope is shrunk for short histories and blended toward a small launch prior for very young games.
- A huge one-day jump off a real base whose peak then decays is read as a spike, not growth: the game is projected from its last day at the spike tail's own decay rate. A second, legacy refit handles last-days towers over a modest baseline. Together these rules removed most false picks in practice.
- Growth persists with a daily retention driven by staying power — favorites share and average session length — and the whole platform's drift (established games' week-over-week daily visits) scales every slope, so viral weeks lift growers and dead weeks damp them.
- Projected totals become breakout probabilities through a logistic map centered on the 100,000-visit line; games clearing the bar are listed. When the platform drifts down hard — the signature of a week where nothing breaks out — the bar rises and the answer is an empty list instead of a guess.

All parameters were fitted on the twelve public practice snapshots in the bounty kit; no hidden data was used.

## Practice results

Scored with the kit's official checker on the public examples:

| Example | Score | | Example | Score |
|---|---|---|---|---|
| ex1 (worked example) | 1.0000 | | p07 | 0.7065 |
| p01 | 0.6131 | | p08 | 0.9337 |
| p02 | 0.6131 | | p09 | 0.8522 |
| p03 | 0.7654 | | p10 | 1.0000 |
| p04 | 0.5531 | | p11 | 1.0000 |
| p05 | 0.6367 | | p12 | 1.0000 |
| p06 | 0.6526 | | | |

Practice mean over the twelve snapshots: **0.7772** — 11 of 12 at 0.6 or better, and all three no-breakout weeks answered with an empty list. The worked example is answered exactly (`["g114"]`).

## Run it

```sh
MAKEFUN_INPUT_DIR=<dir with <id>.in snapshots> MAKEFUN_OUTPUT_DIR=<dir for <id>.out answers> python3 main.py
```

Defaults are `/input` and `/output`. The program is deterministic (byte-identical output across runs), needs no network, and runs each snapshot in well under the 2-second cap.

---

<sub>Entered on [make.fun](https://make.fun/?ref=nghia-trung&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
