#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of small games and ranks the eligible ones (fewer than
25,000 visits) by how likely each is to reach 100,000 total visits within
30 days of the snapshot.

Method, in short: every eligible game gets a 30-day projection of its
daily visits. A log-linear fit over the days the game was actually alive
gives a current level and a growth slope; the slope is shrunk when the
history is short, tilted by how the whole platform is drifting, and then
run forward with a growth rate that decays day by day at a retention set
by the game's staying power (its favorites share and session length).
Games whose recent history is one spike already collapsing are projected
from the spike's tail instead of from the flattering whole-window fit.
The projected total is turned into a breakout probability by a logistic
curve centred on the 100,000-visit line, and the games that clear the bar
are listed, surest first. When the platform drifts down hard -- the
signature of a week in which nothing breaks out -- the bar rises so the
answer is an empty list rather than a guess.

Standard library only. Deterministic: no randomness, no clock, no network.
"""

import json
import math
import os
import sys

ELIGIBLE_VISITS = 25000      # a game is eligible below this many visits
BREAKOUT_VISITS = 100000     # total visits a breakout must reach
HORIZON_DAYS = 30            # days projected past the snapshot
MAX_PICKS = 10               # the answer holds at most this many ids

# --- model parameters (fitted on the kit's twelve practice snapshots) ---
SLOPE_FLOOR = -0.08          # slowest daily log-growth the fit may claim
SLOPE_CEIL = 0.1466          # fastest daily log-growth the fit may claim
SHRINK_DAYS = 3.02           # slope shrinkage: slope *= nz / (nz + this)
LAUNCH_PRIOR = 0.0353        # growth assumed of a just-launched game
LAUNCH_WEIGHT = 2.18         # weight of that prior, in days of history
LAUNCH_MAX_DAYS = 5          # histories this short blend toward the prior
DRIFT_GAIN = 1.47            # how strongly platform drift scales slopes
POST_FLOOR = -0.18           # slope bounds after the drift scaling
POST_CEIL = 0.28
LEVEL_FIT_SHARE = 0.3575     # level: share from the fit, rest from tail mean
LEVEL_CAP = 17000.0          # no game's daily level is taken above this
RETENTION_BASE = 0.99        # daily decay of the growth rate, at z = 0
RETENTION_FAV = 0.02         # retention added per z of favorites share
RETENTION_SESS = 0.0098      # retention added per z of session length
RETENTION_MIN = 0.90
RETENTION_MAX = 0.995
FUTURE_CAP = 540000.0        # projected 30-day visits are capped here
LOGISTIC_WIDTH = 0.2195      # width of the probability curve, in log visits
PICK_BAR = 0.46              # list a game whose probability clears this
GUARD_DRIFT = 0.84           # at or below this drift the week looks dead
GUARD_BAR = 0.70             # ... and the listing bar rises to this
SPIKE_RATIO = 10.34          # a peak this far above the base may be a spike
LASTDAY_JUMP = 2.06          # a final day this far above the day before,
                             # and above the base, is a spike caught early


def median(values):
    """Median of a non-empty sequence of numbers."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return 0.5 * (ordered[mid - 1] + ordered[mid])


def mean(values):
    return sum(values) / len(values)


def log_line_fit(points):
    """Least-squares fit of log(value) against day index.

    `points` is a list of (day_index, value) pairs with value > 0. Returns
    (slope, intercept); with fewer than two points the slope is 0 and the
    intercept is the log of the single value.
    """
    if len(points) < 2:
        return 0.0, math.log(points[-1][1])
    n = len(points)
    sx = sum(p[0] for p in points)
    sy = sum(math.log(p[1]) for p in points)
    sxx = sum(p[0] * p[0] for p in points)
    sxy = sum(p[0] * math.log(p[1]) for p in points)
    denom = n * sxx - sx * sx
    if denom == 0:
        return 0.0, sy / n
    slope = (n * sxy - sx * sy) / denom
    intercept = (sy - slope * sx) / n
    return slope, intercept


def half_ratio(daily):
    """Second-half sum over first-half sum of a daily-visits series."""
    half = len(daily) // 2
    if half == 0:
        return None
    first = sum(daily[:half])
    second = sum(daily[half:])
    if first <= 0:
        return None
    return second / first


def platform_drift(games):
    """How the whole platform's daily visits are drifting.

    The median, over established games (25,000 visits or more), of the
    second half of the window over the first half; 1.0 when it cannot be
    measured.
    """
    ratios = []
    for game in games:
        if game["visits"] >= ELIGIBLE_VISITS:
            ratio = half_ratio(game["daily_visits"])
            if ratio is not None:
                ratios.append(ratio)
    if not ratios:
        return 1.0
    return median(ratios)


def run_forward(level, slope, retention):
    """Project HORIZON_DAYS of daily visits from a starting daily level.

    Each day the visits grow by the current slope, and the slope itself
    decays by the retention factor, so growth that cannot keep its
    audience fades geometrically instead of compounding forever.
    """
    total = 0.0
    value = level
    growth = slope
    for _ in range(HORIZON_DAYS):
        value *= math.exp(growth)
        total += value
        growth *= retention
        if total > FUTURE_CAP:
            return FUTURE_CAP
    return total


def spike_tail_projection(daily, retention):
    """Project a game whose window is one spike and its collapse.

    Returns the projected 30-day visits when the series looks like a
    spike tail -- a peak far above the game's base level, already behind
    it, with the series falling since -- and None when it does not.
    """
    n = len(daily)
    peak = max(daily)
    base = median(daily)
    if base <= 0 or peak <= SPIKE_RATIO * base:
        return None
    peak_day = daily.index(peak)
    if peak_day >= n - 1 or daily[-1] >= peak:
        return None
    tail = [(day, daily[day]) for day in range(peak_day, n) if daily[day] > 0]
    if len(tail) < 2:
        return None
    slope, _intercept = log_line_fit(tail)
    if slope >= 0:
        return None
    return run_forward(float(daily[-1]), slope, retention)


def strip_trailing_towers(daily):
    """Drop final days that are one-day towers over the rest of the series.

    A spike that lands on the last day of the window has not faded yet
    inside the data, but it is the same animal as one that has: a single
    day many times the game's base and many times the day before it. Such
    a day says nothing about the days after the snapshot, so the game is
    projected from the series without it.
    """
    trimmed = list(daily)
    while len(trimmed) >= 5:
        last, prev = trimmed[-1], trimmed[-2]
        base = median(trimmed[:-1])
        if last > LASTDAY_JUMP * max(prev, 1) and last > SPIKE_RATIO * base:
            trimmed.pop()
        else:
            break
    return trimmed


def project_game(game, drift, retention):
    """Project one eligible game's visits over the next 30 days."""
    daily = strip_trailing_towers(game["daily_visits"])
    n = len(daily)
    spiked = spike_tail_projection(daily, retention)
    if spiked is not None:
        return spiked
    active = [(day, daily[day]) for day in range(n) if daily[day] > 0]
    nz = len(active)
    if nz == 0:
        return 0.0
    slope, intercept = log_line_fit(active)
    # The level at the snapshot day, read off the fit as fitted.
    fitted_level = math.exp(intercept + slope * (n - 1))
    # A short history proves little: shrink its slope toward flat.
    slope *= nz / (nz + SHRINK_DAYS)
    # A just-launched game has barely any history at all: lean on the
    # modest growth such launches show on average.
    if nz <= LAUNCH_MAX_DAYS:
        slope = (nz * slope + LAUNCH_WEIGHT * LAUNCH_PRIOR) / (nz + LAUNCH_WEIGHT)
    slope = max(SLOPE_FLOOR, min(SLOPE_CEIL, slope))
    tail_mean = mean(daily[-3:])
    level = LEVEL_FIT_SHARE * fitted_level + (1.0 - LEVEL_FIT_SHARE) * tail_mean
    level = min(level, LEVEL_CAP)
    if level <= 0:
        return 0.0
    # The platform's weather lifts or damps every grower in it.
    slope *= 1.0 + DRIFT_GAIN * (drift - 1.0)
    slope = max(POST_FLOOR, min(POST_CEIL, slope))
    return run_forward(level, slope, retention)


def z_scores(values):
    """Standardise a list of numbers into z-scores (0 when no spread)."""
    if not values:
        return []
    centre = mean(values)
    spread = math.sqrt(mean([(v - centre) ** 2 for v in values]))
    if spread <= 0:
        return [0.0] * len(values)
    return [(v - centre) / spread for v in values]


def forecast(snapshot):
    """Rank one snapshot's eligible games by breakout probability."""
    games = snapshot["games"]
    drift = platform_drift(games)
    eligible = [g for g in games if g["visits"] < ELIGIBLE_VISITS]
    fav_shares = [
        (g["favorites"] / g["visits"]) if g["visits"] > 0 else 0.0
        for g in eligible
    ]
    sessions = [float(g["avg_session_min"]) for g in eligible]
    fav_z = z_scores(fav_shares)
    sess_z = z_scores(sessions)
    scored = []
    for idx, game in enumerate(eligible):
        retention = (
            RETENTION_BASE
            + RETENTION_FAV * fav_z[idx]
            + RETENTION_SESS * sess_z[idx]
        )
        retention = max(RETENTION_MIN, min(RETENTION_MAX, retention))
        future = project_game(game, drift, retention)
        total = game["visits"] + future
        if total <= 0:
            continue
        log_odds = (math.log(total) - math.log(BREAKOUT_VISITS)) / LOGISTIC_WIDTH
        prob = 1.0 / (1.0 + math.exp(-log_odds))
        scored.append((prob, total, game["id"]))
    bar = GUARD_BAR if drift <= GUARD_DRIFT else PICK_BAR
    scored.sort(key=lambda item: (-item[0], -item[1], item[2]))
    return [gid for prob, _total, gid in scored if prob >= bar][:MAX_PICKS]


def process_file(in_path, out_path):
    """Answer one snapshot file; any failure answers with an empty list."""
    ranked = []
    try:
        with open(in_path, "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
        ranked = forecast(snapshot)
    except Exception:
        ranked = []
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump({"ranked": ranked}, handle)
        handle.write("\n")


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if name.endswith(".in"):
            process_file(
                os.path.join(in_dir, name),
                os.path.join(out_dir, name[:-3] + ".out"),
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
