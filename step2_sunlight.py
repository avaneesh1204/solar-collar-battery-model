"""Step 2: how much energy does a small panel on a collar make?

1. Work out where the sun is in the sky for every hour.
2. Work out how much light lands on a tilted panel. A cow faces every
   direction during a day, so I average over 8 compass directions.
3. Take off the losses: shade, dirt and hair, and a hot panel.

Run prepare_data.py first. Every input is in data/solar_inputs.csv.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from step1_power_budget import daily_energy, load_inputs

FOLDER = Path(__file__).parent / "data"


def sun_position(hour_start_utc, latitude, longitude):
    """Height of the sun and its compass direction, in radians, mid-hour."""
    t = hour_start_utc + pd.Timedelta(minutes=30)
    day = t.dayofyear.to_numpy()
    clock = (t.hour + t.minute / 60).to_numpy()

    b = 2 * np.pi * (day - 81) / 364
    clock_correction = (9.87 * np.sin(2 * b) - 7.53 * np.cos(b) - 1.5 * np.sin(b)) / 60
    solar_time = clock + longitude / 15 + clock_correction
    hour_angle = np.radians(15 * (solar_time - 12))
    declination = np.radians(23.45) * np.sin(2 * np.pi * (284 + day) / 365)
    lat = np.radians(latitude)

    sin_height = (np.sin(lat) * np.sin(declination)
                  + np.cos(lat) * np.cos(declination) * np.cos(hour_angle))
    height = np.arcsin(np.clip(sin_height, -1, 1))
    east = -np.cos(declination) * np.sin(hour_angle)
    north = (np.cos(lat) * np.sin(declination)
             - np.sin(lat) * np.cos(declination) * np.cos(hour_angle))
    return height, np.arctan2(east, north)


def light_on_panel(data, p, tilt_degrees=None):
    """Average light on the tilted panel, W/m2, over 8 compass directions."""
    tilt = np.radians(p["panel_tilt"] if tilt_degrees is None else tilt_degrees)
    height, direction = sun_position(data.index, p["latitude"], p["longitude"])
    direct = np.zeros(len(data))
    for facing in np.radians(np.arange(0, 360, 45)):
        hits = (np.sin(height) * np.cos(tilt)
                + np.cos(height) * np.sin(tilt) * np.cos(direction - facing))
        direct += data["direct"].to_numpy() * np.clip(hits, 0, None) / 8
    direct[height <= 0] = 0
    sky = data["diffuse"].to_numpy() * (1 + np.cos(tilt)) / 2
    ground = data["total"].to_numpy() * p["ground_reflection"] * (1 - np.cos(tilt)) / 2
    return direct + sky + ground


def panel_power(data, p):
    """Panel output in mW for every hour, after each loss in turn."""
    out = pd.DataFrame(index=data.index)
    peak = p["panel_peak_power"]  # W at 1000 W/m2, so W/m2 x peak = mW
    out["flat_and_clean"] = data["total"] * peak
    light = light_on_panel(data, p)
    out["after_angle"] = light * peak
    light = light * (1 - p["shade_loss"])
    out["after_shade"] = light * peak
    light = light * (1 - p["dirt_hair_loss"])
    out["after_dirt_hair"] = light * peak
    cell_temp = data["air_temp"] + p["panel_heating"] * light / 1000
    out["panel_mW"] = light * peak * (1 - p["heating_loss_per_degree"] * (cell_temp - 25))
    return out


def load_weather():
    data = pd.read_csv(FOLDER / "waikato_hourly.csv", index_col=0, parse_dates=True)
    data = data.replace(-999, np.nan)
    gaps = int(data.isna().any(axis=1).sum())
    print(f"{len(data):,} hours read, {gaps} with a missing value (filled from the hours around them)")
    return data.interpolate(limit_direction="both")


def by_day(hourly):
    """Energy per New Zealand day, mWh. Standard time, UTC+12. Whole days only."""
    local = hourly.copy()
    local.index = local.index + pd.Timedelta(hours=12)
    days = local.resample("D").sum()
    return days[local.iloc[:, 0].resample("D").count() == 24]


def draw_months(days, need, file):
    """Average and darkest day in each month, against what the collar needs."""
    months = days["panel_mW"].groupby(days.index.month)
    names = [pd.Timestamp(2024, m, 1).strftime("%b") for m in range(1, 13)]
    fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")
    bars = ax.bar(names, months.mean(), width=0.68, color="#2a78d6", label="Average day")
    ax.bar_label(bars, fmt="%.0f", padding=3, fontsize=9, color="0.25")
    ax.plot(names, months.min(), "o", color="black", ms=7, mec="white", mew=1.5,
            label="Darkest day in 5 years")
    ax.axhline(need, color="#D55E00", lw=2, label=f"Collar uses {need:.0f} mWh a day")
    ax.set_ylabel("Panel energy (mWh per day)")
    ax.set_ylim(0, months.mean().max() * 1.28)
    ax.set_title("Modelled energy from a 0.33 W collar panel in Waikato, 2021 to 2025",
                 loc="left", fontsize=11)
    ax.grid(axis="y", color="0.9")
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, ncols=3, loc="upper center", fontsize=9)
    fig.savefig(file, dpi=200)


if __name__ == "__main__":
    p = load_inputs(FOLDER / "solar_inputs.csv")
    data = load_weather()
    need = daily_energy(load_inputs())

    # Check the sun position: direct + sky light on flat ground should rebuild
    # NASA's own total. A wrong clock or a wrong hour label would break this.
    rebuilt = light_on_panel(data, p, tilt_degrees=0)
    print(f"Sun position check: rebuilt total is {rebuilt.sum() / data['total'].sum():.1%} of NASA's,"
          f" typical hourly error {np.sqrt(np.mean((rebuilt - data['total'])**2)):.0f} W/m2")

    hourly = panel_power(data, p)
    hourly["air_temp"] = data["air_temp"]
    hourly[["panel_mW", "air_temp"]].round(3).to_csv(FOLDER / "panel_hourly.csv")
    days = by_day(hourly.drop(columns="air_temp"))

    print(f"\nAverage panel energy per day. The collar needs {need:.0f} mWh")
    monthly = days["panel_mW"].groupby(days.index.month)
    print(f"{'Month':<7}{'mWh/day':>9}{'x need':>8}{'days below need':>17}")
    for month, d in monthly:
        name = pd.Timestamp(2024, month, 1).strftime("%b")
        print(f"{name:<7}{d.mean():>9.0f}{d.mean() / need:>8.1f}{(d < need).mean():>17.0%}")

    june = days[days.index.month == 6].mean()
    print("\nWhere the energy goes in June, mWh/day")
    for step, value in june.items():
        print(f"  {step:<17}{value:>7.0f}")

    print("\nDarkest runs of days in the data")
    for n in (1, 3, 7, 14):
        run = days["panel_mW"].rolling(n).mean()
        print(f"  {n:>2} days: {run.min():>5.0f} mWh/day, ending {run.idxmin():%d %b %Y}")

    picture = Path(__file__).parent / "step2_sunlight.png"
    draw_months(days, need, picture)
    print(f"\nChart saved to {picture}")
    plt.show()  # opens the chart in a window. Close it to finish the script
