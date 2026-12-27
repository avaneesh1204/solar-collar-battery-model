"""Checks for step 1. Run with: python test_step1.py"""
from step1_power_budget import DAY, load_inputs, lora_airtime, power_budget

p = load_inputs()
rows = {r[0]: r for r in power_budget(p)}

# Hand calculation: 1440 fixes x 5 s = 2 hours. 12.2 mA x 3 V x 2 h = 73.2 mWh
assert abs(rows["GPS fixes"][3] - 73.2) < 0.01

# Published LoRa airtimes for a 23-byte message at 125 kHz: SF7 61.7 ms, SF12 1482.8 ms
assert abs(lora_airtime(23, 7) - 0.0617) < 0.0001
assert abs(lora_airtime(23, 12) - 1.4828) < 0.0001

# GPS states and processor states must each add up to one full day
assert abs(sum(rows[k][2] for k in rows if k.startswith("GPS")) - DAY) < 1e-6
assert abs(sum(rows[k][2] for k in rows if k.startswith("Processor")) - DAY) < 1e-6
print("All step 1 checks passed")
