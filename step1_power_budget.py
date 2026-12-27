"""Step 1: how much energy does a solar GPS collar use in one day?

For each job:  energy (mWh) = current (mA) x voltage (V) x hours on per day

This is a generic collar built from datasheet values for similar parts.
It is not based on any company's product or data.
Every input, with its source, is in data/power_inputs.csv.
"""
import csv
import math
from pathlib import Path

DAY = 24 * 3600  # seconds in a day
INPUT_FILE = Path(__file__).parent / "data" / "power_inputs.csv"


def load_inputs(path=INPUT_FILE):
    """Read the input table into a dictionary of name -> number."""
    with open(path, newline="") as f:
        return {row["name"]: float(row["value"]) for row in csv.DictReader(f)}


def lora_airtime(size_bytes, sf, bandwidth=125_000, preamble=8):
    """Seconds needed to send one LoRa message (Semtech's standard formula)."""
    symbol = 2**sf / bandwidth
    slow = 1 if sf >= 11 else 0  # extra protection used at SF11 and SF12
    bits = 8 * size_bytes - 4 * sf + 28 + 16
    payload_symbols = 8 + max(math.ceil(bits / (4 * (sf - 2 * slow))) * 5, 0)
    return (preamble + 4.25 + payload_symbols) * symbol


def power_budget(p):
    """Return a list of (job, current in mA, seconds on per day, mWh per day)."""
    fixes = DAY / p["gps_fix_interval"]
    refreshes = DAY / p["gps_orbit_refresh_interval"]
    messages = DAY / p["message_interval"]
    airtime = lora_airtime(p["message_size"], p["lora_spreading_factor"])
    cue_seconds = p["cues_per_day"] * p["cue_time"]

    fix_seconds = fixes * p["gps_fix_time"]
    refresh_seconds = refreshes * p["gps_orbit_refresh_time"]
    gps_off_seconds = max(DAY - fix_seconds - refresh_seconds, 0)
    awake_seconds = DAY * p["mcu_awake_fraction"]

    jobs = [
        ("GPS fixes", p["gps_on_current"], fix_seconds),
        ("GPS orbit data download", p["gps_on_current"], refresh_seconds),
        ("GPS standby", p["gps_standby_current"] / 1000, gps_off_seconds),
        ("Processor awake", p["mcu_active_current"] / 1000, awake_seconds),
        ("Processor asleep", p["mcu_sleep_current"] / 1000, DAY - awake_seconds),
        ("Radio sending", p["radio_tx_current"], messages * airtime),
        ("Radio listening", p["radio_rx_current"], messages * p["rx_time_per_message"]),
        ("Radio asleep", p["radio_sleep_current"] / 1000, DAY),
        ("Motion sensor", p["motion_sensor_current"] / 1000, DAY),
        ("Sound", p["buzzer_current"], cue_seconds),
        ("Vibration", p["vibration_current"], cue_seconds),
    ]
    return [(name, mA, s, mA * p["supply_voltage"] * s / 3600) for name, mA, s in jobs]


def daily_energy(p):
    """mWh per day taken from the battery, including the converter loss."""
    return sum(row[3] for row in power_budget(p)) / p["converter_efficiency"]


if __name__ == "__main__":
    p = load_inputs()
    rows = power_budget(p)
    parts = sum(r[3] for r in rows)
    battery = daily_energy(p)

    print(f"{'Job':<26}{'mA':>9}{'s per day':>11}{'mWh/day':>9}{'share':>8}")
    for name, mA, s, mWh in sorted(rows, key=lambda r: -r[3]):
        print(f"{name:<26}{mA:>9.4g}{s:>11.1f}{mWh:>9.2f}{mWh / parts:>8.1%}")
    print(f"\nUsed by the parts:      {parts:6.1f} mWh/day")
    print(f"Lost in the converter:  {battery - parts:6.1f} mWh/day")
    print(f"Taken from the battery: {battery:6.1f} mWh/day"
          f"  (average {battery / 24:.2f} mW)")

    print("\nThe GPS time per fix is my least certain input:")
    for t in (1, 2, 5, 10, 15):
        print(f"  {t:>2} s per fix -> {daily_energy({**p, 'gps_fix_time': t}):6.1f} mWh/day")
