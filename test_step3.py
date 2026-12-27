"""Checks for step 3. They need no download. Run with: python test_step3.py"""
import numpy as np

from step1_power_budget import load_inputs
from step3_battery import FOLDER, cold_loss, run_battery

p = load_inputs(FOLDER / "data" / "battery_inputs.csv")
warm = np.full(24 * 40, 25.0)
dark = np.zeros(24 * 40)

# No sun, 100 mWh a day, no leak: 95% of 1850 mWh should last 17.6 days
simple = {**p, "self_discharge_per_month": 0, "age_loss_per_year": 0, "age_loss_per_full_cycle": 0}
r = run_battery(dark, warm, 100, simple)
assert abs(r["on"].sum() / 24 - 0.95 * 1850 / 100) < 0.1

# Once it is flat, the collar uses nothing
assert r["used"][~r["on"].shift(fill_value=True)].sum() == 0

# Energy adds up: start + stored = end + used + leaked + wasted
sun = np.tile(np.r_[np.zeros(12), np.full(12, 30.0)], 40)
r = run_battery(sun, warm, 100, p)
start = 1850
out = r["charge_mWh"].iloc[-1] + r[["used", "leaked", "wasted"]].sum().sum()
assert abs(start + r["stored"].sum() - out) < 1e-6
assert r["charge"].max() <= 1 + 1e-9

# Cold: 40% out of reach at -10 C, nothing at 25 C, and no charging below 0 C
assert abs(cold_loss(-10, p) - 0.40) < 1e-9 and cold_loss(25, p) == 0
assert run_battery(sun, warm - 26, 100, p)["stored"].sum() == 0

# 300 full cycles take 20% of the capacity
assert abs(300 * p["age_loss_per_full_cycle"] - 0.20) < 0.001
print("All step 3 checks passed")
