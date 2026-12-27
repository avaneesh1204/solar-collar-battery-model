"""Checks for step 4. Run prepare_data.py first, then: python test_step4.py"""
from step2_sunlight import load_weather
from step4_what_helps import CHANGES, load_all, simulate, winter_low, with_change

inputs = load_all()

# Each change must alter exactly one input and leave the original alone
for name, table, key, better in CHANGES:
    changed, old, new = with_change(inputs, table, key, better, 1.25)
    different = [(t, k) for t in inputs for k in inputs[t] if inputs[t][k] != changed[t][k]]
    assert different == [(table, key)]
    assert abs(new / old - (1.25 if better == "more" else 0.75)) < 1e-9

# With no change, step 4 must give the same lowest charge as step 3
assert abs(winter_low(simulate(inputs, load_weather())) - 92.7) < 0.1
print("All step 4 checks passed")
