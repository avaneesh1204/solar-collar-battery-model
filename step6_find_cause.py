"""Step 6: work out what is wrong with each collar, from its readings alone.

Five clues, each with a physical meaning, are worked out for every collar.
Simple rules then check them in a fixed order. The limits in the rules are
chosen on the tuning fleet. step6_final_test.py then uses them on a new fleet.

Run step5_fleet.py first.
"""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = Path(__file__).parent
LIMITS = FOLDER / "data" / "step6_limits.json"
NORMAL = "none"

# Checked in this order. The first rule that fires gives the answer.
RULES = [
    # clue, fires when the clue is, answer
    ("days_without_change", "above", "wrong battery reading"),
    ("highest_use", "above", "GPS stuck on"),
    ("charging_strength", "below", "heavy shade"),
    ("gap_when_full", "above", "wrong battery reading"),
    ("measured_capacity", "below", "aged battery"),
]


def find_clues(readings):
    """Five clues per collar. Missing readings are left out."""
    level, charging, used = (np.asarray(readings[k], float).reshape(-1, 24, readings[k].shape[1])
                             for k in ("battery_percent", "charging_mWh", "used_mWh"))
    days, _, n = level.shape
    clues = pd.DataFrame(index=pd.RangeIndex(n, name="collar"))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # days with no readings at all

        # 1. Frozen sensor: days on which the battery level never moves
        enough = np.isfinite(level).sum(axis=1) >= 12
        still = (np.nanmax(level, axis=1) == np.nanmin(level, axis=1)) & enough
        clues["days_without_change"] = still.sum(axis=0)

        # 2. Energy use: the highest weekly middle value, mWh per day
        per_day = pd.DataFrame(np.nanmedian(used, axis=1) * 24)
        clues["highest_use"] = per_day.rolling(7, min_periods=3).median().max().to_numpy()

        # 3. Panel strength: morning charging compared with the middle of the fleet.
        #    In the early morning nobody is full yet, so the panel sets the pace.
        morning = charging[:, 7:10]
        typical = np.nanmedian(morning, axis=2, keepdims=True)
        seen = np.isfinite(morning)
        clues["charging_strength"] = (np.nansum(morning, axis=(0, 1))
                                      / (typical * seen).sum(axis=(0, 1)))

        # 4. A full battery takes in only what the collar uses. When that happens
        #    around midday, the level should read 100%. The clue is how far off it is.
        noon_in, noon_out, noon_level = charging[:, 11:15], used[:, 11:15], level[:, 11:15]
        balanced = (np.abs(noon_in - noon_out) <= 0.25 * noon_out).sum(axis=1) >= 3
        gap = np.where(balanced, 100 - np.nanmedian(noon_level, axis=1), np.nan)
        last = [gap[np.isfinite(gap[:, i]), i][-10:] for i in range(n)]
        clues["gap_when_full"] = [np.median(g) if len(g) >= 5 else 0.0 for g in last]

        # 5. Battery size: energy used at night divided by the fall in level, mAh
        level_h, used_h = level.reshape(-1, n), used.reshape(-1, n)
        clock = np.arange(12)
        fall, energy = np.zeros(n), np.zeros(n)
        for day in range(days - 1):
            night = slice(day * 24 + 18, day * 24 + 30)
            y, u = level_h[night], used_h[night]
            ok = np.isfinite(y)
            t = np.where(ok, clock[:, None], np.nan)
            dt, dy = t - np.nanmean(t, axis=0), y - np.nanmean(y, axis=0)
            slope = -np.nansum(dt * dy, axis=0) / np.nansum(dt**2, axis=0)  # % per hour
            good = ok.sum(axis=0) >= 8
            fall += np.where(good, slope, 0)
            energy += np.where(good, np.nanmean(u, axis=0), 0)
        clues["measured_capacity"] = np.where(fall > 0, 100 * energy / fall / 3.7, np.inf)
    return clues


def decide(clues, limits):
    """Apply the rules in order. Collars that pass every rule are normal."""
    answer = pd.Series(NORMAL, index=clues.index)
    open_cases = pd.Series(True, index=clues.index)
    for (clue, side, fault), limit in zip(RULES, limits):
        fires = clues[clue] > limit if side == "above" else clues[clue] < limit
        answer[open_cases & fires] = fault
        open_cases &= ~fires
    return answer


def choose_limits(clues, truth):
    """For each rule in turn, take the limit with the fewest mistakes."""
    limits = []
    left = pd.Series(True, index=clues.index)
    for number, (clue, side, fault) in enumerate(RULES):
        values = clues.loc[left, clue].replace(np.inf, 1e9)
        # Two rules look for a wrong battery reading. The first is only for frozen
        # sensors, so it is not blamed for leaving the others to the later rule.
        later = {f for _, _, f in RULES[number + 1:]}
        is_fault = truth[left] == fault
        steps = np.sort(values.unique())
        middles = (steps[1:] + steps[:-1]) / 2
        mistakes = []
        for m in middles:
            fires = values > m if side == "above" else values < m
            wrong = (fires & ~is_fault).sum()
            missed = (~fires & is_fault).sum()
            mistakes.append(wrong * 1000 + missed if fault in later else wrong + missed)
        mistakes = np.array(mistakes)
        best = np.flatnonzero(mistakes == mistakes.min())
        widest = best[np.argmax((steps[1:] - steps[:-1])[best])]  # the clearest gap
        limits.append(float(middles[widest]))
        fires = clues[clue] > limits[-1] if side == "above" else clues[clue] < limits[-1]
        left &= ~fires
    return limits


def score(answer, truth):
    """Table of true fault (rows) against the answer given (columns)."""
    names = [NORMAL, "heavy shade", "aged battery", "GPS stuck on", "wrong battery reading"]
    return pd.crosstab(truth, answer).reindex(index=names, columns=names, fill_value=0)


def print_score(table):
    print("Rows: the truth. Columns: what the code said.\n")
    print(table.to_string())
    right = np.diag(table)
    faulty = table.iloc[1:].to_numpy()
    print(f"\nRight answers: {right.sum()} of {table.to_numpy().sum()} ({right.sum() / table.to_numpy().sum():.1%})")
    print(f"Faulty collars with the right cause: {right[1:].sum()} of {faulty.sum()} ({right[1:].sum() / faulty.sum():.1%})")
    print(f"Faulty collars missed (called normal): {faulty[:, 0].sum()}")
    print(f"False alarms on normal collars: {table.iloc[0, 1:].sum()} of {table.iloc[0].sum()}")


if __name__ == "__main__":
    readings = np.load(FOLDER / "data" / "fleet_tuning.npz")
    truth = pd.read_csv(FOLDER / "data" / "fleet_tuning_truth.csv", index_col=0,
                        keep_default_na=False)["fault"]
    clues = find_clues({k: readings[k] for k in readings.files if k != "hours"})
    limits = choose_limits(clues, truth)
    LIMITS.write_text(json.dumps(limits, indent=1))

    print("Rules, in order")
    for (clue, side, fault), limit in zip(RULES, limits):
        print(f"  {clue:<20} {side} {limit:>7.4g}  -> {fault}")
    print("\nScore on the tuning fleet (the limits were chosen on it, so this is flattering)")
    print_score(score(decide(clues, limits), truth))
