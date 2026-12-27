"""Checks for step 7. Run prepare_data.py first, then: python test_step7.py"""
import numpy as np

from step5_fleet import make_fleet
from step7_experiment import FLEET, OLD, UPDATE_DAY, coin_toss, compare, measure

group = coin_toss(1000)
assert group.sum() == 500

# An "update" to the old setting must change nothing at all
plain, _, _ = make_fleet(**FLEET)
same, _, _ = make_fleet(**FLEET, update=(np.full(1000, OLD), UPDATE_DAY))
assert all(np.array_equal(plain[k], same[k], equal_nan=True) for k in plain)

# A real update must change nothing before its day, and lower the use after it
new, _, _ = make_fleet(**FLEET, update=(np.full(1000, 75), UPDATE_DAY))
first = UPDATE_DAY * 24
assert np.array_equal(plain["used_mWh"][:first], new["used_mWh"][:first], equal_nan=True)
assert measure(new)["use"].mean() < measure(plain)["use"].mean()

# The comparison finds a known difference, and finds nothing in pure noise
rng = np.random.default_rng(0)
noise = rng.normal(0, 1, 1000)
d, low, high, p = compare(noise + 0.5 * group, group)
assert low < 0.5 < high and p < 0.001
false_alarms = np.mean([compare(rng.normal(0, 1, 60), coin_toss(60, i))[3] < 0.05 for i in range(60)])
assert false_alarms < 0.20  # about 0.05 expected
print("All step 7 checks passed")
