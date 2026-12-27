"""Checks for step 6 on small made-up readings. Run with: python test_step6.py"""
import numpy as np
import pandas as pd

from step6_find_cause import RULES, decide, find_clues

# Three identical, noise-free collars: 4 mWh an hour all day, charged from 7 to 11,
# full from then until sunset. Battery 500 mAh x 3.7 V = 1850 mWh.
days, n = 60, 3
used = np.full((24, n), 4.0)
charging = np.zeros((24, n))
charging[7:11] = 15 + 4
charging[11:18] = 4
level = np.zeros((24, n))
charge = 1850 - 4 * 6 - 4 * 7  # at 7 am, after 13 hours with no sun
start = charge
for h in list(range(7, 24)) + list(range(0, 7)):
    charge = min(charge + charging[h, 0] - 4, 1850)
    level[h] = 100 * charge / 1850
readings = {"battery_percent": np.tile(level, (days, 1)), "charging_mWh": np.tile(charging, (days, 1)),
            "used_mWh": np.tile(used, (days, 1))}
readings["battery_percent"][:, 1] -= 20   # collar 1 reads 20 points low
readings["battery_percent"][:, 2] = 97    # collar 2 is frozen
clues = find_clues(readings)
assert np.allclose(clues["highest_use"], 96) and np.allclose(clues["charging_strength"], 1)
assert abs(clues["measured_capacity"][0] - 500) < 1
assert abs(clues["gap_when_full"][1] - 20) < 0.5 and clues["gap_when_full"][0] < 0.5
assert list(clues["days_without_change"]) == [0, 0, 60]

# Each rule fires alone, and the first one in the list wins
limits = [30, 250, 0.5, 6, 360]
normal = {"days_without_change": 0, "highest_use": 100, "charging_strength": 1,
          "gap_when_full": 0, "measured_capacity": 480}
bad = {"days_without_change": 99, "highest_use": 900, "charging_strength": 0.1,
       "gap_when_full": 50, "measured_capacity": 100}
assert decide(pd.DataFrame([normal]), limits)[0] == "none"
for clue, _, fault in RULES:
    assert decide(pd.DataFrame([{**normal, clue: bad[clue]}]), limits)[0] == fault
assert decide(pd.DataFrame([bad]), limits)[0] == RULES[0][2]
print("All step 6 checks passed")
