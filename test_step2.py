"""Checks for step 2 that need no download. Run with: python test_step2.py"""
import numpy as np
import pandas as pd

from step1_power_budget import load_inputs
from step2_sunlight import FOLDER, light_on_panel, sun_position

p = load_inputs(FOLDER / "solar_inputs.csv")
year = pd.date_range("2023-01-01", "2023-12-31 23:00", freq="h")
height, direction = sun_position(year, p["latitude"], p["longitude"])
top = pd.Series(np.degrees(height), year + pd.Timedelta(hours=12))

# Noon sun height = 90 - 37.79 -/+ 23.45 degrees at the shortest and longest day
assert abs(top["2023-06-21"].max() - 28.8) < 1
assert abs(top["2023-12-22"].max() - 75.7) < 1

# In the southern hemisphere the midwinter noon sun is in the north
noon = top["2023-06-21"].idxmax() - pd.Timedelta(hours=12)
assert np.cos(direction[year.get_loc(noon)]) > 0.95

# A flat panel under a plain grey sky gets exactly the sky light
grey = pd.DataFrame({"total": 100.0, "direct": 0.0, "diffuse": 100.0}, index=year)
assert np.allclose(light_on_panel(grey, p, tilt_degrees=0), 100)
print("All step 2 checks passed")
