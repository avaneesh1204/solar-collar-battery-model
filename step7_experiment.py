"""Step 7: test a firmware change on half the fleet.

The change comes from step 4: a GPS fix every 75 seconds instead of every 60.
A coin toss decides which collars get it, on 1 June. The other half keeps the old
firmware. Both halves have the same weather, so any difference beyond luck comes
from the firmware.

Decided before looking at any result:
  main measure    lowest battery level each collar reports from June to August
  second measure  energy used per day from June to August
  main comparison all 1,000 collars, including the faulty ones

The fleet is simulated, so I can also run the same collars with nobody updated
and with everybody updated. That gives the true effect, to check the experiment.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from step1_power_budget import daily_energy, load_inputs
from step5_fleet import make_fleet

FOLDER = Path(__file__).parent
FLEET = {"seed": 4, "year": 2025}
OLD, NEW = 60, 75      # seconds between GPS fixes
UPDATE_DAY = 31        # 1 June, counted from 1 May
REPEATS = 10_000


def coin_toss(n, seed=7):
    """Exactly half the collars, picked at random."""
    group = np.zeros(n, bool)
    group[np.random.default_rng(seed).permutation(n)[: n // 2]] = True
    return group


def measure(readings):
    """Both measures for every collar, from what it reported."""
    start = UPDATE_DAY * 24
    return pd.DataFrame({
        "lowest": np.nanmin(readings["battery_percent"][start:], axis=0),
        "use": 24 * np.nanmean(readings["used_mWh"][start:], axis=0),
        "use_before": 24 * np.nanmean(readings["used_mWh"][:start], axis=0),
    })


def compare(values, updated, seed=0):
    """Updated half minus old half, with a 95% range and a shuffle test.

    Range: draw new halves from the collars again and again and see how much the
    difference moves. Shuffle test: mix up the labels and count how often luck
    alone gives a difference this big.
    """
    rng = np.random.default_rng(seed)
    a, b = values[updated], values[~updated]
    difference = a.mean() - b.mean()
    draws = np.array([rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean()
                      for _ in range(REPEATS)])
    low, high = np.percentile(draws, [2.5, 97.5])
    luck = np.empty(REPEATS)
    for i in range(REPEATS):
        mixed = rng.permutation(updated)
        luck[i] = values[mixed].mean() - values[~mixed].mean()
    p = (np.sum(np.abs(luck) >= abs(difference)) + 1) / (REPEATS + 1)
    return difference, low, high, p


def predictions():
    """What steps 1 and 4 said the change would do."""
    power = load_inputs(FOLDER / "data" / "power_inputs.csv")
    use = daily_energy({**power, "gps_fix_interval": NEW}) - daily_energy(power)
    ranking = pd.read_csv(FOLDER / "data" / "step4_ranking.csv")
    gps = ranking[(ranking["change"] == "Longer time between GPS fixes")
                  & (ranking["step"] == "25% change")].set_index("collar")["gain"]
    return use, gps.iloc[0], gps.iloc[1]  # normal collar first, then the hard case


def run_experiment():
    n = int(load_inputs(FOLDER / "data" / "fleet_inputs.csv")["collars"])
    updated = coin_toss(n)
    worlds = {name: make_fleet(**FLEET, update=(np.where(who, NEW, OLD), UPDATE_DAY))
              for name, who in (("trial", updated), ("nobody", updated & False),
                                ("everybody", updated | True))}
    results = {name: measure(world[0]) for name, world in worlds.items()}
    fault = worlds["trial"][1]["fault"]
    true_effect = results["everybody"] - results["nobody"]
    use, normal_gain, hard_gain = predictions()

    rows = []
    for name, who, gain in (("All collars", fault == fault, np.nan),
                            ("Normal collars", fault == "none", normal_gain),
                            ("Heavy shade", fault == "heavy shade", hard_gain)):
        who = who.to_numpy()
        for measured, predicted in (("lowest", gain), ("use", use)):
            values = results["trial"][measured].to_numpy()[who]
            difference, low, high, p = compare(values, updated[who])
            rows.append({"collars": name, "measure": measured, "updated": int(updated[who].sum()),
                         "old": int((~updated[who]).sum()), "difference": difference, "low": low,
                         "high": high, "p": p, "predicted": predicted,
                         "true": true_effect[measured].to_numpy()[who].mean()})
    before = compare(results["trial"]["use_before"].to_numpy(), updated)
    return pd.DataFrame(rows), before


def draw_effects(table):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True, layout="constrained")
    titles = {"use": "Energy use (mWh per day)", "lowest": "Lowest battery level (percentage points)"}
    for ax, measured in zip(axes, ("use", "lowest")):
        rows = table[table["measure"] == measured].reset_index(drop=True)
        y = -rows.index.to_numpy()
        ax.axvline(0, color="0.6", lw=1)
        ax.errorbar(rows["difference"], y, xerr=[rows["difference"] - rows["low"],
                    rows["high"] - rows["difference"]], fmt="o", color="#2a78d6", ms=7, capsize=4,
                    label="Experiment, with 95% range")
        ax.plot(rows["predicted"], y - 0.22, "D", color="#D55E00", ms=6, label="Predicted by steps 1 and 4")
        ax.plot(rows["true"], y + 0.22, "|", color="black", ms=13, mew=2.5, label="True effect in the simulation")
        ax.set_yticks(y, [f"{r['collars']}\n({r['updated']} updated, {r['old']} not)" for _, r in rows.iterrows()])
        ax.set_ylim(-2.5, 0.5)
        ax.set_title(titles[measured], loc="left", fontsize=10)
        ax.set_xlabel("Change caused by the update")
        ax.grid(axis="x", color="0.9")
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=3,
               frameon=False, fontsize=9)
    return fig


if __name__ == "__main__":
    table, before = run_experiment()
    print(f"\nMay, before the update: use differs by {before[0]:+.1f} mWh/day"
          f" (95% range {before[1]:+.1f} to {before[2]:+.1f})")
    for measured, unit in (("lowest", "points"), ("use", "mWh/day")):
        print(f"\nChange in {'lowest battery level' if measured == 'lowest' else 'energy use'}, {unit}")
        print(f"{'Collars':<16}{'Updated':>8}{'Old':>6}{'Difference':>12}{'95% range':>18}{'p':>9}"
              f"{'Predicted':>11}{'True':>8}")
        for _, r in table[table["measure"] == measured].iterrows():
            span = f"{r['low']:+.1f} to {r['high']:+.1f}"
            guess = "-" if np.isnan(r["predicted"]) else f"{r['predicted']:+.1f}"
            print(f"{r['collars']:<16}{r['updated']:>8}{r['old']:>6}{r['difference']:>+12.1f}{span:>18}"
                  f"{r['p']:>9.4f}{guess:>11}{r['true']:>+8.1f}")
    table.round(4).to_csv(FOLDER / "data" / "step7_results.csv", index=False)

    picture = FOLDER / "step7_experiment.png"
    draw_effects(table).savefig(picture, dpi=200)
    print(f"\nChart saved to {picture}")
    plt.show()  # opens the chart in a window. Close it to finish the script
