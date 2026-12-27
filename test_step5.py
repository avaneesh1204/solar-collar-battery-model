"""Checks for step 5. Run prepare_data.py first, then: python test_step5.py"""
import numpy as np
import pandas as pd

from step1_power_budget import daily_energy, load_inputs
from step2_sunlight import panel_power
from step3_battery import run_battery
from step5_fleet import FAULTS, FOLDER, TUNING, make_fleet, run_fleet, winter_weather

power, solar, battery = (load_inputs(FOLDER / "data" / f"{n}_inputs.csv")
                         for n in ("power", "solar", "battery"))

# The fleet version of the battery must match step 3, also for a collar that goes flat
weather = winter_weather(TUNING["year"])
temperature = weather["air_temp"].to_numpy()
need = daily_energy(power)
shades = [0.30, 0.90]
panel = np.column_stack([panel_power(weather, {**solar, "shade_loss": s})["panel_mW"] for s in shades])
c = pd.DataFrame({"capacity": [500.0, 500.0], "health": [1.0, 0.8]})
level, accepted, used, on = run_fleet(panel, np.full(panel.shape, need / 24), temperature, c, battery)
for i in range(2):
    one = run_battery(panel[:, i], temperature, need, battery, c["health"][i])
    assert np.allclose(one["charge"], level[:, i]) and (one["on"].to_numpy() == on[:, i]).all()
assert not on[:, 1].all()  # the shaded one did go flat

# The fleet has the planned numbers, the same seed gives the same fleet
readings, truth, hours = make_fleet(**TUNING)
assert (truth["fault"].value_counts()[FAULTS] == 50).all() and len(truth) == 1000
again, _, _ = make_fleet(**TUNING)
assert all(np.array_equal(readings[k], again[k], equal_nan=True) for k in readings)

# The readings must not carry the answers
assert set(readings) == {"battery_percent", "charging_mWh", "used_mWh", "temperature_C"}
print("All step 5 checks passed")
