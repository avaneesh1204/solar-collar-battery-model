"""Download hourly sunlight and air temperature for Waikato from NASA POWER.

Run this once. It needs the internet and takes about a minute.
It writes data/waikato_hourly.csv, which step 2 reads.
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

from step1_power_budget import load_inputs

FOLDER = Path(__file__).parent / "data"
OUTPUT = FOLDER / "waikato_hourly.csv"
YEARS = range(2021, 2026)
URL = "https://power.larc.nasa.gov/api/temporal/hourly/point"
COLUMNS = {
    "ALLSKY_SFC_SW_DWN": "total",     # all light on flat ground, W/m2
    "ALLSKY_SFC_SW_DNI": "direct",    # light straight from the sun, W/m2
    "ALLSKY_SFC_SW_DIFF": "diffuse",  # light from the sky and clouds, W/m2
    "T2M": "air_temp",                # air temperature at 2 m, C
}


def download_year(year, latitude, longitude):
    question = urllib.parse.urlencode({
        "parameters": ",".join(COLUMNS),
        "community": "RE",
        "latitude": latitude,
        "longitude": longitude,
        "start": f"{year}0101",
        "end": f"{year}1231",
        "format": "JSON",
        "time-standard": "UTC",
    })
    with urllib.request.urlopen(f"{URL}?{question}", timeout=180) as reply:
        return tidy(json.load(reply))


def tidy(answer):
    """Turn NASA's answer into a table with one row per hour."""
    table = pd.DataFrame(answer["properties"]["parameter"]).rename(columns=COLUMNS)
    table.index = pd.to_datetime(table.index, format="%Y%m%d%H")
    table.index.name = "hour_utc"
    return table[list(COLUMNS.values())].sort_index()


if __name__ == "__main__":
    p = load_inputs(FOLDER / "solar_inputs.csv")
    years = []
    for year in YEARS:
        print(f"Downloading {year} ...")
        years.append(download_year(year, p["latitude"], p["longitude"]))
    data = pd.concat(years)
    missing = (data == -999).sum()  # NASA writes -999 where it has no value
    data.to_csv(OUTPUT)
    print(f"Saved {len(data):,} hours to {OUTPUT}")
    print("Missing values:", dict(missing))
