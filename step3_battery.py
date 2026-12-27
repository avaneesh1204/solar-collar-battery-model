"""Step 3: how full is the battery, hour by hour?

new charge = old charge + energy from the panel - energy the collar uses

The battery has limits: it can be full, it can be empty, it loses some energy
while charging, it gives less when cold, it leaks a little and it gets older.

Run prepare_data.py and step2_sunlight.py first. Inputs: data/battery_inputs.csv.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from step1_power_budget import daily_energy, load_inputs

FOLDER = Path(__file__).parent


def cold_loss(temperature, p):
    """Share of the battery that cannot be reached at this temperature."""
    per_degree = (1 - p["capacity_at_minus_10"]) / 35  # 35 degrees from -10 to 25 C
    return np.clip((25 - temperature) * per_degree, 0, 1)


def run_battery(panel_mWh, air_temp, use_per_day, p, health=1.0):
    """Follow the battery through every hour. Returns one row per hour.

    health is the share of the original capacity that is left at the start.
    """
    new_capacity = p["battery_capacity"] * p["battery_voltage"]  # mWh
    use = use_per_day / 24
    leak = p["self_discharge_per_month"] / (30 * 24)
    ageing = p["age_loss_per_year"] / (365 * 24)
    locked_share = cold_loss(np.asarray(air_temp, float), p)
    panel = np.asarray(panel_mWh, float)
    can_charge = np.asarray(air_temp, float) >= p["min_charging_temp"]

    charge = health * new_capacity  # start full
    on = True
    rows = []
    for hour in range(len(panel)):
        capacity = health * new_capacity
        stored = panel[hour] * p["charging_efficiency"] * can_charge[hour]
        leaked = charge * leak
        used = use if on else 0.0
        used = min(used, charge + stored - leaked)

        charge = charge + stored - leaked - used
        wasted = max(charge - capacity, 0.0)  # no room left in the battery
        charge = charge - wasted

        # The cold hides part of the charge, so the collar can stop early
        reachable = charge / capacity - locked_share[hour]
        if on and reachable <= p["switch_off_charge"]:
            on = False
        elif not on and reachable >= p["switch_on_charge"]:
            on = True

        health -= ageing + p["age_loss_per_full_cycle"] * used / new_capacity
        rows.append((charge, charge / capacity, reachable, on, stored, used,
                     leaked, wasted, health))
    return pd.DataFrame(rows, columns=["charge_mWh", "charge", "reachable", "on", "stored",
                                       "used", "leaked", "wasted", "health"])


def load_hours():
    """Panel energy and air temperature for every hour, in New Zealand time."""
    hours = pd.read_csv(FOLDER / "data" / "panel_hourly.csv", index_col=0, parse_dates=True)
    hours.index = hours.index + pd.Timedelta(hours=12)  # standard time, UTC+12
    return hours


def summary(result):
    """Lowest charge and number of flat days in each year."""
    year = result.index.year
    flat = (~result["on"]).groupby(result.index.normalize()).any()
    table = pd.DataFrame({
        "lowest charge": result["charge"].groupby(year).min(),
        "when": result["charge"].groupby(year).idxmin(),
        "lowest reachable": result["reachable"].groupby(year).min(),
        "flat days": flat.groupby(flat.index.year).sum(),
        "capacity left": result["health"].groupby(year).last(),
    })
    return table[table.index <= 2025]  # the last 12 hours fall in January 2026


def print_summary(title, result):
    print(f"\n{title}")
    print(f"{'Year':<6}{'Lowest charge':>14}{'When':>16}{'After cold':>12}"
          f"{'Flat days':>11}{'Capacity left':>15}")
    for year, r in summary(result).iterrows():
        when = r["when"].strftime("%d %b %H:%M")
        print(f"{year:<6}{r['lowest charge']:>14.1%}{when:>16}{r['lowest reachable']:>12.1%}"
              f"{r['flat days']:>11}{r['capacity left']:>15.1%}")


def draw_battery(new, old, p):
    """Top: lowest charge of each day. Bottom: the hours around the worst point."""
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(8, 6.4), layout="constrained")
    for result, name, color, style in ((new, "New battery", "#2a78d6", "-"),
                                       (old, "Old battery, 80% health", "#D55E00", "--")):
        daily = 100 * result["charge"].resample("D").min()
        top.plot(daily.index, daily, style, color=color, lw=1.2, label=name)
        worst = old["charge"].idxmin()
        near = 100 * result["charge"][worst - pd.Timedelta(days=5): worst + pd.Timedelta(days=5)]
        bottom.plot(near.index, near, style, color=color, lw=1.8, label=name)
    for ax in (top, bottom):
        ax.set_ylabel("Battery charge (%)")
        ax.grid(axis="y", color="0.9")
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    top.axhline(100 * p["switch_off_charge"], color="black", lw=1.2, ls=":",
                label="Collar switches off (at 25 °C)")
    top.set_ylim(0, 105)
    bottom.set_ylim(88, 101)  # zoomed in, so the daily rise and fall can be seen
    top.set_title("Lowest charge of each day, modelled for Waikato weather", loc="left", fontsize=11)
    bottom.set_title(f"Zoomed in: hour by hour around the lowest point, {worst:%B %Y}", loc="left", fontsize=11)
    bottom.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%d %b"))
    top.legend(loc="center left", fontsize=9, facecolor="white", edgecolor="none", framealpha=1)
    return fig


if __name__ == "__main__":
    p = load_inputs(FOLDER / "data" / "battery_inputs.csv")
    hours = load_hours()
    need = daily_energy(load_inputs())

    results = {}
    for name, health in (("New battery", 1.0), ("Old battery", p["old_battery_health"])):
        result = run_battery(hours["panel_mW"], hours["air_temp"], need, p, health)
        result.index = hours.index
        print_summary(f"{name}, starts with {health:.0%} of its capacity", result)
        results[name] = result

    new = results["New battery"]
    days = len(new) / 24
    print("\nNew battery, average mWh per day")
    print(f"  From the panel          {hours['panel_mW'].sum() / days:>6.0f}")
    print(f"  Lost while charging     {(hours['panel_mW'].sum() - new['stored'].sum()) / days:>6.0f}")
    print(f"  Wasted, battery full    {new['wasted'].sum() / days:>6.0f}")
    print(f"  Used by the collar      {new['used'].sum() / days:>6.0f}")
    print(f"  Leaked                  {new['leaked'].sum() / days:>6.1f}")

    picture = FOLDER / "step3_battery.png"
    draw_battery(new, results["Old battery"], p).savefig(picture, dpi=200)
    print(f"\nChart saved to {picture}")
    plt.show()  # opens the chart in a window. Close it to finish the script
