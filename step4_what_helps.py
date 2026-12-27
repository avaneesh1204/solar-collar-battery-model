"""Step 4: which change helps the battery most?

I change one thing at a time, by the same share, and keep everything else fixed.
Then I rank the changes by how much they raise the lowest winter charge.

Each change is tried on two collars: a normal one (30% shade) and a hard case
that spends its life under trees (80% shade).

Run prepare_data.py first.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from step1_power_budget import daily_energy, load_inputs
from step2_sunlight import load_weather, panel_power
from step3_battery import run_battery

FOLDER = Path(__file__).parent
COLLARS = {"Normal collar, 30% shade": 0.30, "Hard case, 80% shade": 0.80}
STEPS = {"25% change": 1.25, "Double or half": 2.0}
LESS = {1.25: 0.75, 2.0: 0.5}  # the same two steps when less is better

# name of the change, input table, input, and whether more or less of it is better
CHANGES = [
    ("Longer time between GPS fixes", "power", "gps_fix_interval", "more"),
    ("Longer time between messages", "power", "message_interval", "more"),
    ("Bigger panel", "solar", "panel_peak_power", "more"),
    ("Bigger battery", "battery", "battery_capacity", "more"),
    ("Less shade", "solar", "shade_loss", "less"),
]


def load_all():
    return {name: load_inputs(FOLDER / "data" / f"{name}_inputs.csv")
            for name in ("power", "solar", "battery")}


def simulate(inputs, weather):
    """Run steps 1 to 3 for one collar. Returns one row per hour, New Zealand time."""
    panel = panel_power(weather, inputs["solar"])["panel_mW"]
    result = run_battery(panel, weather["air_temp"], daily_energy(inputs["power"]),
                         inputs["battery"])
    result.index = weather.index + pd.Timedelta(hours=12)
    return result


def winter_low(result):
    """Lowest battery charge in June, July and August over all years, in %."""
    return 100 * result["charge"][result.index.month.isin([6, 7, 8])].min()


def flat_days_per_year(result):
    flat = (~result["on"]).groupby(result.index.normalize()).any()
    return flat.sum() / (len(result) / 24 / 365.25)


def with_change(inputs, table, key, better, size):
    """Copy the inputs and change one of them."""
    changed = {name: dict(values) for name, values in inputs.items()}
    old = changed[table][key]
    changed[table][key] = old * size if better == "more" else old * LESS[size]
    return changed, old, changed[table][key]


def try_everything(weather):
    rows = []
    for collar, shade in COLLARS.items():
        inputs = load_all()
        inputs["solar"]["shade_loss"] = shade
        before = winter_low(simulate(inputs, weather))
        for step, size in STEPS.items():
            for name, table, key, better in CHANGES:
                changed, old, new = with_change(inputs, table, key, better, size)
                result = simulate(changed, weather)
                rows.append({"collar": collar, "step": step, "change": name, "from": old,
                             "to": new, "before": before, "after": winter_low(result),
                             "flat days per year": flat_days_per_year(result)})
    table = pd.DataFrame(rows)
    table["gain"] = table["after"] - table["before"]
    return table


def draw_ranking(table):
    """Gain from a 25% change, both collars, in the order of the hard case."""
    small = table[table["step"] == "25% change"]
    order = small[small["collar"].str.startswith("Hard")].sort_values("gain")["change"]
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.4), sharex=True, sharey=True,
                             layout="constrained")
    for ax, (collar, rows) in zip(axes, small.groupby("collar", sort=False)):
        gain = rows.set_index("change")["gain"][order]
        bars = ax.barh(gain.index, gain, height=0.62, color="#2a78d6")
        ax.bar_label(bars, fmt="%+.1f", padding=3, fontsize=9)
        ax.set_title(f"{collar}\nLowest charge now: {rows['before'].iloc[0]:.0f}%",
                     loc="left", fontsize=10)
        ax.grid(axis="x", color="0.9")
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_xlim(0, small["gain"].max() * 1.18)
    fig.supxlabel("Rise in the lowest winter charge from a 25% change (percentage points)",
                  fontsize=10)
    return fig


if __name__ == "__main__":
    table = try_everything(load_weather())
    for (collar, step), rows in table.groupby(["collar", "step"], sort=False):
        print(f"\n{collar}. {step}. Lowest winter charge before: {rows['before'].iloc[0]:.1f}%")
        print(f"{'Change':<32}{'From':>8}{'To':>9}{'Lowest':>9}{'Gain':>8}{'Flat days/yr':>14}")
        for _, r in rows.sort_values("gain", ascending=False).iterrows():
            print(f"{r['change']:<32}{r['from']:>8.4g}{r['to']:>9.4g}{r['after']:>8.1f}%"
                  f"{r['gain']:>+8.1f}{r['flat days per year']:>14.1f}")
    table.round(3).to_csv(FOLDER / "data" / "step4_ranking.csv", index=False)

    picture = FOLDER / "step4_ranking.png"
    draw_ranking(table).savefig(picture, dpi=200)
    print(f"\nChart saved to {picture}")
    plt.show()  # opens the chart in a window. Close it to finish the script
