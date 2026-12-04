"""Undervisited Radar: rank the next Roblox breakout.

Approach: a physics-style projection per eligible game, with the spike
artefacts of the simulation cleaned out before anything is fitted.

For every game under 25,000 visits we look at its last days of daily
visits (the days since its release, at most the 14 in the snapshot):

* Spike cleaning. The simulation plants one-day wonders: a flat game
  jumps 10-30x for a day or three and fades. Taken at face value those
  days make a dead game look like a rocket, so any day that towers over
  the window's median day is dropped before anything is fitted.
* Trend. A log-linear least-squares fit over the surviving days gives a
  level and a daily growth slope (blended slightly toward the slope of
  the recent half of the window). The slope is shrunk toward zero for
  short histories, blended toward a small launch prior for games with
  at most five active days, clamped, and scaled by the platform drift
  (the median second-half / first-half daily-visits ratio of the big,
  established games: in a viral week everything grows faster).
* Projection. The level (a blend of the fitted level and the mean of
  the last three clean days, capped) is grown for 30 days with a growth
  rate that decays geometrically; the decay (retention) is kinder to
  games whose favorites share and session length sit above the
  snapshot's averages, because staying power is what lets growth last.
* Decision. The projected total (visits + the next 30 days) is mapped
  through a logistic curve centred on the 100,000 breakout line, and
  games are listed, best first, while that probability clears a bar.
  In a dead week (platform drift low) the bar rises sharply, so the
  answer stays empty when nothing is really moving.

The program is deterministic: no randomness, no clock, no network.
It reads the single snapshot in the input directory and writes
{"ranked": [...]} to the matching file in the output directory.
"""

import json
import math
import os
import sys

# --- calibration constants (fitted on the public practice snapshots) ---
SPIKE_RATIO = 5.0       # a day above this x the median day is a spike day
SHRINK_DAYS = 3.03      # slope shrinkage: slope *= nz / (nz + SHRINK_DAYS)
RECENT_W = 0.15         # slope blend toward the recent half's slope
SLOPE_LO = -0.2827      # slope clamps, before and after drift scaling
SLOPE_HI = 0.1642
POST_LO = -0.0353
POST_HI = 0.3727
LAUNCH_PRIOR = 0.0113   # growth prior for games with <= 5 active days
LAUNCH_WEIGHT = 3.7596
DRIFT_GAIN = 0.9675     # slope *= 1 + DRIFT_GAIN * (drift - 1)
FIT_SHARE = 0.8476      # level = FIT_SHARE * fitted + (1 - FIT_SHARE) * last3
LEVEL_CAP = 3000.0
RHO_BASE = 0.995        # retention = RHO_BASE + RHO_FAV * z_fav + RHO_SES * z_ses
RHO_FAV = 0.0351
RHO_SES = 0.0056
RHO_LO = 0.90
RHO_HI = 0.995
FUTURE_CAP = 486694.0   # the next 30 days can add at most this much
LOGISTIC_WIDTH = 0.08
PICK_BAR = 0.75         # list games whose breakout probability clears this
DEAD_DRIFT = 0.88       # at or below this platform drift the week is dead
DEAD_BAR = 1.01         # ... and nothing is listed at all


def _median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        return 0.0
    mid = n // 2
    if n % 2:
        return float(s[mid])
    return 0.5 * (s[mid - 1] + s[mid])


def platform_drift(games):
    """Median second-half / first-half daily ratio of established games."""
    ratios = []
    for g in games:
        if g["visits"] >= 25000:
            d = g["daily_visits"]
            half = len(d) // 2
            first = sum(d[:half])
            second = sum(d[half:])
            if first > 0:
                ratios.append(second / first)
    if not ratios:
        return 1.0
    return _median(ratios)


def _fit_line(xs, vals):
    """Least-squares line on log1p(vals); returns (slope, intercept)."""
    n = len(vals)
    if n == 0:
        return 0.0, 0.0
    if n == 1:
        return 0.0, math.log1p(vals[0])
    xm = sum(xs) / n
    ym = sum(math.log1p(v) for v in vals) / n
    den = sum((x - xm) ** 2 for x in xs)
    if den == 0.0:
        return 0.0, ym
    num = sum((x - xm) * (math.log1p(v) - ym) for x, v in zip(xs, vals))
    slope = num / den
    return slope, ym - slope * xm


def clean_window(daily):
    """Return (xs, vals) of the window with spike days removed.

    A day counts as a spike day when it exceeds SPIKE_RATIO times the
    window's median day; such days are one-off surges that say nothing
    about the days after the snapshot. If removing them would leave
    fewer than three days, the window is kept as it is.
    """
    med = _median([float(v) for v in daily])
    keep = [i for i, v in enumerate(daily) if v <= SPIKE_RATIO * (med + 1.0)]
    if len(keep) < 3:
        keep = list(range(len(daily)))
    return keep, [float(daily[i]) for i in keep]


def game_projection(game, drift, fav_z, ses_z):
    """Projected visits 30 days after the snapshot (future part only)."""
    daily = game["daily_visits"]
    ndays = len(daily)
    active_n = max(1, min(ndays, int(game.get("days_since_release", ndays))))
    window = daily[ndays - active_n:]
    xs, vals = clean_window(window)
    if not vals:
        return 0.0
    slope, intercept = _fit_line(xs, vals)
    fitted_level = max(0.0, math.expm1(min(30.0, intercept + slope * (active_n - 1))))
    recent = [(x, v) for x, v in zip(xs, vals) if x >= active_n / 2.0]
    if len(recent) >= 2:
        slope_r, _ = _fit_line([x for x, _ in recent], [v for _, v in recent])
        slope = (1.0 - RECENT_W) * slope + RECENT_W * slope_r
    last3 = sum(vals[-3:]) / len(vals[-3:])
    nz = sum(1 for v in vals if v > 0)
    n_clean = len(vals)

    slope *= nz / (nz + SHRINK_DAYS)
    if n_clean <= 5:
        slope = (slope * n_clean + LAUNCH_PRIOR * LAUNCH_WEIGHT) / (n_clean + LAUNCH_WEIGHT)
    slope = max(SLOPE_LO, min(SLOPE_HI, slope))
    slope *= 1.0 + DRIFT_GAIN * (drift - 1.0)
    slope = max(POST_LO, min(POST_HI, slope))

    level = FIT_SHARE * fitted_level + (1.0 - FIT_SHARE) * last3
    level = min(level, LEVEL_CAP)
    rho = RHO_BASE + RHO_FAV * fav_z + RHO_SES * ses_z
    rho = max(RHO_LO, min(RHO_HI, rho))

    future = 0.0
    for t in range(1, 31):
        cum = slope * (1.0 - rho ** t) / (1.0 - rho)
        future += level * math.exp(max(-20.0, min(20.0, cum)))
        if future >= FUTURE_CAP:
            return FUTURE_CAP
    return min(future, FUTURE_CAP)


def rank_snapshot(snapshot):
    games = snapshot["games"]
    drift = platform_drift(games)
    eligible = [g for g in games if g["visits"] < 25000]
    if not eligible:
        return []
    favs = [g["favorites"] / max(g["visits"], 1) for g in eligible]
    sess = [g.get("avg_session_min", 0.0) or 0.0 for g in eligible]
    fav_mean = sum(favs) / len(favs)
    ses_mean = sum(sess) / len(sess)
    fav_sd = math.sqrt(sum((v - fav_mean) ** 2 for v in favs) / len(favs)) or 1.0
    ses_sd = math.sqrt(sum((v - ses_mean) ** 2 for v in sess) / len(sess)) or 1.0

    scored = []
    for g, fv, sv in zip(eligible, favs, sess):
        fav_z = (fv - fav_mean) / fav_sd
        ses_z = (sv - ses_mean) / ses_sd
        future = game_projection(g, drift, fav_z, ses_z)
        total = g["visits"] + future
        z = (math.log(max(total, 1.0)) - math.log(100000.0)) / LOGISTIC_WIDTH
        p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
        scored.append((g["id"], p))
    bar = DEAD_BAR if drift <= DEAD_DRIFT else PICK_BAR
    scored.sort(key=lambda item: (-item[1], item[0]))
    return [gid for gid, p in scored if p >= bar][:10]


def main(argv):
    in_dir = argv[1] if len(argv) > 1 else "/input"
    out_dir = argv[2] if len(argv) > 2 else "/output"
    names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    if not names:
        return 0
    name = names[0]
    with open(os.path.join(in_dir, name), "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    ranked = rank_snapshot(snapshot)
    os.makedirs(out_dir, exist_ok=True)
    out_name = name[:-3] + ".out"
    with open(os.path.join(out_dir, out_name), "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
