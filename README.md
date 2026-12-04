[![make.fun · Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/nghiagu2005-ui/undervisited-radar-01/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/nghiagu2005-ui/undervisited-radar-01/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar — breakout forecaster

`main.py` reads one snapshot of small Roblox games and ranks the games
under 25,000 visits that it expects to pass 100,000 visits within the
30 days after the snapshot. It is a single-file, standard-library-only
Python program: deterministic, no network, and it answers a full-size
snapshot in about a twentieth of a second.

## Approach

The forecaster is a physics-style projection whose constants were
fitted at build time on the twelve public practice snapshots, by direct
optimization of the official checker score (coordinate descent with
random restarts), after two simpler fitted models — a logistic
regression on per-game features and a window-constrained variant of the
same projection — generalized worse under leave-one-snapshot-out
cross-validation and were discarded.

Per eligible game:

1. **Spike cleaning.** The simulated snapshots plant one-day wonders:
   flat games that jump 10–30× for a day or three and fade. Any day
   above 5× the window's median day is dropped before fitting, so a
   spike-and-fade game is projected from its baseline, not its spike.
2. **Trend fit.** A log-linear least-squares fit over the surviving
   days (at their original positions) gives a level and a daily growth
   slope, blended 15% toward the slope of the window's recent half.
   The slope is shrunk by nz/(nz + 3.03) for short histories, blended
   toward a 0.0113 launch prior for games with at most five clean days,
   clamped to [−0.2827, 0.1642], scaled by the platform drift (the
   median second-half/first-half daily ratio of established games)
   with gain 0.9675, and re-clamped to [−0.0353, 0.3727].
3. **Projection.** The level — 84.76% fitted level, 15.24% mean of the
   last three clean days, capped at 3,000 — is grown over 30 days with
   geometrically decaying growth. The daily retention is
   0.995 + 0.0351·z(favorites share) + 0.0056·z(session minutes),
   clamped to [0.90, 0.995], so games with above-average staying power
   keep their growth longer. The 30-day future is capped at 486,694.
4. **Decision.** The projected total is mapped through a logistic
   curve of width 0.08 centred on the 100,000 line; games are listed,
   best first, while the probability is at least 0.75 (at most 10).
   When the platform drift is at most 0.88 — a dead week — nothing is
   listed at all.

## Practice results

Scored with the kit's official checker on the public examples
(dev-phase cases; each practice case passes at 0.4, the example at 1.0):

| Case | Score | | Case | Score |
|---|---|---|---|---|
| ex1 | 1.0000 | | p07 | 0.6281 |
| p01 | 0.6131 | | p08 | 0.9364 |
| p02 | 0.6131 | | p09 | 0.9337 |
| p03 | 0.7654 | | p10 | 1.0000 (empty, correct) |
| p04 | 0.6992 | | p11 | 1.0000 (empty, correct) |
| p05 | 0.6367 | | p12 | 1.0000 (empty, correct) |
| p06 | 0.5857 | | | |

Practice mean over p01–p12: **0.7843**. All three no-breakout weeks are
answered with an empty list, the example is answered exactly, and two
runs over every case produce byte-identical output.

An honest caveat from the build: leave-one-snapshot-out
cross-validation of the fitted-model family on only twelve practice
snapshots was much weaker (means of roughly 0.52–0.66 across the
variants tried), so the practice mean above should be read as an
in-sample fit, not as a promised hidden-test score.
