"""Step 5: a simulated fleet of 1,000 collars, some with a hidden fault.

THE FLEET IS SIMULATED. No real collar or animal data is used. Only the weather
is real (NASA POWER).

Each collar gets normal differences and runs through one winter with the model
from steps 1 to 3. Then I make the readings imperfect, as a real collar's would
be: noise, small sensor errors and missing hours. A flat collar sends nothing.

Two files come out:
  fleet_tuning.npz         what the collars report. Step 6 may only use this.
  fleet_tuning_truth.csv   the hidden answers, used only to score step 6.

Run prepare_data.py first. Inputs: data/fleet_inputs.csv.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from step1_power_budget import daily_energy, load_inputs
from step2_sunlight import load_weather, panel_power
from step3_battery import cold_loss

FOLDER = Path(__file__).parent
FAULTS = ["heavy shade", "aged battery", "GPS stuck on", "wrong battery reading"]
TUNING = {"seed": 1, "year": 2024}  # step 6 tests on another seed and another winter


def winter_weather(year):
    """Hourly weather from 1 May to 31 August, New Zealand time."""
    weather = load_weather()
    local = weather.index + pd.Timedelta(hours=12)
    return weather[(local >= f"{year}-05-01") & (local < f"{year}-09-01")]


def pick_collars(f, solar, battery, rng):
    """Give every collar its own properties, then add the faults."""
    n = int(f["collars"])
    yearly_loss = battery["age_loss_per_year"] + 20 * battery["age_loss_per_full_cycle"]
    c = pd.DataFrame({
        "fault": "none",
        "fix_time": 5 * np.exp(rng.normal(0, f["fix_time_spread"], n)),
        "shade": np.clip(rng.normal(solar["shade_loss"], f["shade_spread"], n), 0.02, 0.60),
        "dirt": rng.uniform(f["dirt_low"], f["dirt_high"], n),
        "panel": solar["panel_peak_power"] * rng.uniform(1 - f["panel_tolerance"],
                                                         1 + f["panel_tolerance"], n),
        "capacity": rng.uniform(f["capacity_low"], f["capacity_high"], n),
        # about 20 full cycles a year (step 3), plus ageing with time
        "health": 1 - yearly_loss * rng.uniform(0, f["oldest_normal_age"], n),
        "gps_stuck": 0.0,
        "start_day": 0,
        "reading_fault": "",
        "reading_size": 0.0,
    })
    k = int(f["collars_per_fault"])
    chosen = rng.permutation(n)[: k * len(FAULTS)].reshape(len(FAULTS), k)
    for fault, who in zip(FAULTS, chosen):
        c.loc[who, "fault"] = fault
        if fault == "heavy shade":
            c.loc[who, "shade"] = rng.uniform(f["heavy_shade_low"], f["heavy_shade_high"], k)
        elif fault == "aged battery":
            c.loc[who, "health"] = rng.uniform(f["aged_health_low"], f["aged_health_high"], k)
        elif fault == "GPS stuck on":
            c.loc[who, "gps_stuck"] = rng.uniform(f["gps_stuck_low"], f["gps_stuck_high"], k)
            c.loc[who, "start_day"] = rng.integers(0, int(f["latest_fault_start"]), k)  # the bug starts in May or June
        else:
            kind = rng.choice(["reads low", "drifts down", "frozen"], k)
            size = np.select([kind == "reads low", kind == "drifts down"],
                             [rng.uniform(f["reads_low_min"], f["reads_low_max"], k),
                              rng.uniform(f["drift_min"], f["drift_max"], k)], 0)
            c.loc[who, "reading_fault"] = kind
            c.loc[who, "reading_size"] = size  # points, or points per day
            c.loc[who, "start_day"] = rng.integers(0, int(f["latest_fault_start"]), k)
    c.index.name = "collar"
    return c


def energy_in_and_out(c, f, power, solar, weather, rng):
    """Panel energy and energy use for every hour and collar, mWh."""
    hours = len(weather)
    day = np.arange(hours) // 24
    panel = np.empty((hours, len(c)))
    use = np.empty((hours, len(c)))
    always_on = daily_energy({**power, "gps_fix_time": power["gps_fix_interval"],
                              "gps_orbit_refresh_time": 0}) / 24
    for i, collar in c.iterrows():
        shade = np.clip(collar["shade"] + rng.normal(0, f["shade_daily_spread"], day[-1] + 1), 0, 0.98)
        own = {**solar, "shade_loss": shade[day], "dirt_hair_loss": collar["dirt"],
               "panel_peak_power": collar["panel"]}
        panel[:, i] = panel_power(weather, own)["panel_mW"]
        normal = daily_energy({**power, "gps_fix_time": collar["fix_time"]}) / 24
        stuck = collar["gps_stuck"] * (day >= collar["start_day"])
        if "new_interval" in c:  # step 7: a firmware update partway through the winter
            updated = daily_energy({**power, "gps_fix_time": collar["fix_time"],
                                    "gps_fix_interval": collar["new_interval"]}) / 24
            normal = np.where(day >= collar["update_day"], updated, normal)
        use[:, i] = normal * (1 - stuck) + always_on * stuck
    return panel, use


def run_fleet(panel, use, temperature, c, battery):
    """Step 3's battery, for all collars at once. Same rules, same order."""
    new_capacity = c["capacity"].to_numpy() * battery["battery_voltage"]
    health = c["health"].to_numpy(copy=True)
    leak = battery["self_discharge_per_month"] / (30 * 24)
    ageing = battery["age_loss_per_year"] / (365 * 24)
    locked = cold_loss(np.asarray(temperature, float), battery)
    charge = health * new_capacity
    on = np.ones(len(c), bool)
    level, accepted, used_all, on_all = (np.empty(panel.shape) for _ in range(4))
    for h in range(len(panel)):
        capacity = health * new_capacity
        stored = panel[h] * battery["charging_efficiency"]
        if temperature[h] < battery["min_charging_temp"]:
            stored = stored * 0
        leaked = charge * leak
        used = np.minimum(np.where(on, use[h], 0), charge + stored - leaked)
        charge = charge + stored - leaked - used
        wasted = np.maximum(charge - capacity, 0)
        charge = charge - wasted
        reachable = charge / capacity - locked[h]
        on = np.where(on, reachable > battery["switch_off_charge"],
                      reachable >= battery["switch_on_charge"])
        health = health - ageing - battery["age_loss_per_full_cycle"] * used / new_capacity
        level[h], accepted[h], used_all[h], on_all[h] = charge / capacity, stored - wasted, used, on
    return level, accepted, used_all, on_all.astype(bool)


def make_readings(level, accepted, used, on, temperature, c, f, rng):
    """What the collars report. Missing readings are NaN."""
    shape = level.shape
    day = (np.arange(shape[0]) // 24)[:, None]
    reading = 100 * level
    size = c["reading_size"].to_numpy()
    kind = c["reading_fault"].to_numpy()
    since = np.maximum(day - c["start_day"].to_numpy(), 0)
    reading = reading - np.where(kind == "reads low", size * (day >= c["start_day"].to_numpy()), 0)
    reading = reading - np.where(kind == "drifts down", size * since, 0)
    reading = reading + rng.normal(0, f["battery_reading_noise"], shape)
    for i in np.flatnonzero(kind == "frozen"):
        first = int(c["start_day"][i]) * 24
        reading[first:, i] = reading[first, i]
    reading = np.clip(np.round(reading), 0, 100)

    def energy(true):
        bias = 1 + rng.normal(0, f["energy_reading_bias"], shape[1])
        return np.round(true * bias * (1 + rng.normal(0, f["energy_reading_noise"], shape)), 2)

    report = {"battery_percent": reading, "charging_mWh": energy(accepted),
              "used_mWh": energy(used),
              "temperature_C": np.round(temperature[:, None] + rng.normal(0, 0.5, shape), 1)}

    lost = rng.random(shape) < f["readings_lost"]
    for i in range(shape[1]):
        for _ in range(rng.poisson(f["gaps_per_collar"])):
            first = rng.integers(0, shape[0])
            lost[first: first + rng.integers(6, 73), i] = True
    lost |= ~on  # a flat collar sends nothing
    return {name: np.where(lost, np.nan, values).astype("float32") for name, values in report.items()}


def make_fleet(seed, year, changes=None, update=None):
    """Returns the readings, the hidden truth and the hours.

    changes replaces some of the fleet inputs, for example to make faults milder.
    update gives each collar's GPS interval after a firmware update, and its day.
    """
    rng = np.random.default_rng(seed)
    f, power, solar, battery = (load_inputs(FOLDER / "data" / f"{name}_inputs.csv")
                                for name in ("fleet", "power", "solar", "battery"))
    f.update(changes or {})
    weather = winter_weather(year)
    temperature = weather["air_temp"].to_numpy()
    c = pick_collars(f, solar, battery, rng)
    if update is not None:
        c["new_interval"], c["update_day"] = update
    panel, use = energy_in_and_out(c, f, power, solar, weather, rng)
    level, accepted, used, on = run_fleet(panel, use, temperature, c, battery)
    readings = make_readings(level, accepted, used, on, temperature, c, f, rng)
    c["true_lowest_percent"] = 100 * level.min(axis=0)
    c["true_flat_days"] = (~on).reshape(-1, 24, len(c)).any(axis=1).sum(axis=0)
    return readings, c, weather.index + pd.Timedelta(hours=12)


def draw_examples(readings, c, hours):
    """One typical collar of each kind: the battery level it reports."""
    kinds = ["none"] + FAULTS
    names = ["Normal", "Heavy shade", "Aged battery", "GPS stuck on", "Wrong battery reading"]
    fig, axes = plt.subplots(len(kinds), 1, figsize=(8, 7.6), sharex=True, sharey=True,
                             layout="constrained")
    for ax, kind, name in zip(axes, kinds, names):
        group = c[c["fault"] == kind]
        lowest = pd.Series(np.nanmin(readings["battery_percent"][:, group.index], axis=0), group.index)
        example = (lowest - lowest.median()).abs().idxmin()  # the middle collar of its kind
        ax.plot(hours, readings["battery_percent"][:, example], lw=1,
                color="0.35" if kind == "none" else "#2a78d6")
        ax.set_title(f"{name} (collar {example})", loc="left", fontsize=10)
        ax.set_ylim(0, 105)
        ax.set_yticks([0, 50, 100])
        ax.grid(axis="y", color="0.9")
        ax.spines[["top", "right"]].set_visible(False)
    axes[-1].xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%d %b"))
    fig.supylabel("Battery level the collar reports (%)", fontsize=10)
    fig.suptitle(f"Simulated collars, winter {hours[0].year}. Gaps are missing readings", fontsize=11)
    return fig


if __name__ == "__main__":
    readings, c, hours = make_fleet(**TUNING)
    np.savez_compressed(FOLDER / "data" / "fleet_tuning.npz", hours=hours.astype("datetime64[s]").to_numpy(),
                        **readings)
    c.round(4).to_csv(FOLDER / "data" / "fleet_tuning_truth.csv")

    got = readings["battery_percent"]
    c["lowest_reading"] = np.nanmin(got, axis=0)
    c["missing"] = np.isnan(got).mean(axis=0)
    print(f"\nSimulated fleet: {len(c):,} collars, {len(hours):,} hours, winter {hours[0].year}")
    print(f"{'Hidden fault':<24}{'Collars':>8}{'Lowest reading':>16}{'True lowest':>13}"
          f"{'Went flat':>11}{'Missing hours':>15}")
    for fault in ["none"] + FAULTS:
        g = c[c["fault"] == fault]
        print(f"{fault:<24}{len(g):>8}{g['lowest_reading'].median():>15.0f}%"
              f"{g['true_lowest_percent'].median():>12.0f}%{(g['true_flat_days'] > 0).mean():>11.0%}"
              f"{g['missing'].mean():>15.1%}")
    print("Lowest reading and true lowest are the middle collar of each group.")

    picture = FOLDER / "step5_fleet.png"
    draw_examples(readings, c, hours).savefig(picture, dpi=200)
    print(f"\nChart saved to {picture}")
    plt.show()  # opens the chart in a window. Close it to finish the script
