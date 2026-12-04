# undervisited-radar-01

[![make.fun · Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/nghiagu2005-ui/undervisited-radar-01/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/nghiagu2005-ui/undervisited-radar-01/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A breakout forecaster in a single Python file (standard library only). For each snapshot it projects every eligible game (under 25,000 visits) 30 days ahead and lists the games most likely to pass 100,000 visits, surest first.

How it works:

- A log-linear fit over each game's active days gives its current level and growth slope; the slope is shrunk for short histories and blended toward a small launch prior for very young games.
- A huge one-day jump off a real base whose peak then decays is read as a spike, not growth: the game is projected from its last day at the spike tail's own decay rate. This one rule removed most false picks in practice.
- Growth persists with a daily retention driven by staying power — favorites share and average session length — and the whole platform's drift (established games' week-over-week daily visits) scales every slope, so viral weeks lift growers and dead weeks damp them.
- Projections become breakout probabilities; games clearing the bar are listed (at most ten). When the platform drifts down hard — the signature of a week where nothing breaks out — the bar rises and the answer is an empty list.

Parameters were fitted by grid search on the twelve public practice snapshots in the bounty kit: mean checker score 0.78, with 11 of 12 snapshots at 0.6 or better and all three no-breakout weeks answered empty.

## Run it

```sh
MAKEFUN_INPUT_DIR=<dir with <id>.in snapshots> MAKEFUN_OUTPUT_DIR=<dir for <id>.out answers> python3 main.py
```

Defaults are `/input` and `/output`. The program is deterministic, needs no network, and runs each snapshot in well under the 2-second cap.

---

<sub>Entered on [make.fun](https://make.fun/?ref=nghia-trung&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
