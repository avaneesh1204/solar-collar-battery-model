# Battery model for a solar GPS collar

This project models the battery of a solar-powered GPS collar for cattle in Waikato, New Zealand. It works out how much energy a collar uses, how much a small panel makes, and how full the battery is in every hour of five years. I then simulated a fleet of 1,000 collars with hidden faults, and wrote rules that find the cause of each fault from the readings alone.

The fleet is simulated. No readings come from real collars or animals, and this isn't based on any company's product or data. The weather is real, and the power numbers come from datasheets for similar parts.

## Results

- The collar uses 101 mWh a day, and GPS fixes take 80% of what the parts use.
- In June, the darkest month, the panel makes 368 mWh on an average day. A healthy collar never goes flat in the model. Its lowest charge in five years is 92.7%.
- Collars go flat from faults or very heavy shade: 23 to 32 days a year at 85% shade, and 266 to 300 days with the GPS stuck on.
- On a new fleet, the rules found the right cause for 199 of 200 faulty collars, with 1 false alarm in 800 normal ones. When every fault was mild, they found only 66 of 200.
- A simulated firmware update, a GPS fix every 75 seconds in place of 60, raised the lowest battery level of normal collars by 1.6 points. The model had predicted 1.8.

![Panel energy per month against what the collar uses](step2_sunlight.png)

## What helps most

I changed one input at a time by 25% and measured how much the lowest winter charge rose, in percentage points.

![Rise in the lowest winter charge from each change](step4_ranking.png)

- The normal collar has energy to spare, so every change is small. A longer time between GPS fixes helps most.
- At 80% shade, the collar stores about 90 mWh a day in June and uses 101, so it drains slowly. Anything that closes that gap helps a lot. A bigger battery only delays it.
- Cutting 80% shade by a quarter doubles the light on the panel, so shade had a bigger step than the other changes.

## Finding the cause

Each collar reports its battery level, energy charged, energy used and temperature every hour, with noise and missing readings. The code works out five clues and checks them in this order:

| Clue | Fires when | Answer |
|---|---|---|
| Days the battery level never moves | above 31 days | Wrong battery reading |
| Highest weekly energy use | above 261 mWh a day | GPS stuck on |
| Morning charging against the middle of the fleet | below 0.53 | Heavy shade |
| Distance from 100% when the battery is full | above 6.2 points | Wrong battery reading |
| Battery size measured at night | below 361 mAh | Aged battery |

I chose the limits on one fleet (winter 2024), locked them, and ran each test once on a new fleet (winter 2025).

![What the code said against the real cause, for both tests](step6_final_test.png)

- Test 1 has the same fault sizes as the tuning fleet. Those faults are far from normal, which makes them easy to find.
- Test 2 has only mild faults. The rules missed 134 of 200, and 49 of the 50 mild GPS bugs.
- The rules never mixed up one fault with another. They either missed the fault or named it correctly.

## The firmware experiment

A random half of 1,000 new collars got the update on 1 June. Because the fleet is simulated, I could also run it with everybody updated and with nobody updated, which gives the true effect.

![Change caused by the update](step7_experiment.png)

| Lowest battery level, points | Experiment (95% range) | Predicted | True |
|---|---|---|---|
| Normal collars | +1.6 (+1.3 to +1.9) | +1.8 | +1.5 |
| Heavy shade | +8.6 (-4.7 to +22.9) | +41.1 | +7.9 |
| All collars | +4.1 (+1.5 to +6.7) | none | +1.8 |

- The result for all collars was more than double the true effect. By luck, the half without the update got 31 of the 50 heavily shaded collars and 36 of the 50 with wrong readings. Next time I would split each kind of collar evenly first.
- The heavy shade prediction was far too high. It was made for exactly 80% shade, where a small saving is enough to stop the drain. The group runs from 75% to 95%.

## Run it

You need Python 3.10 or newer. The weather data is already in `data/waikato_hourly.csv`.

```
pip install -r requirements.txt
python step1_power_budget.py
python step2_sunlight.py
python step3_battery.py
python step4_what_helps.py
python step5_fleet.py
python step6_find_cause.py
python step6_final_test.py
python step7_experiment.py
```

Run them in this order, because the later steps read files that the earlier ones write. Steps 2 to 5, the final test and step 7 open a chart. Close its window to finish the script. The `test_step` files check each step, and `prepare_data.py` shows how the weather was downloaded.

## Assumptions

The model has 70 inputs, and 45 of them are my assumptions. The rest come from datasheets or published figures. [ASSUMPTIONS.md](ASSUMPTIONS.md) has every input with its source, and the limits of each step.

The most important ones are 5 seconds per GPS fix and 30% shade. At 2 seconds per fix, the collar uses about half as much energy.

<details>
<summary>All 45 assumptions</summary>

Energy used

| Assumption | Value | Reason |
|---|---|---|
| supply voltage | 3.0 V | Common supply for all parts. Most of the datasheet currents below are quoted at 3 V |
| converter efficiency | 0.90 fraction | Typical for a small buck converter between battery and electronics |
| mcu awake fraction | 0.02 fraction | Processor awake 2% of the day to read sensors and run its code |
| gps fix time | 5 s | Datasheet hot start is 1 s with a strong simulated signal. 5 s allows for a moving neck and a poor sky view |
| gps orbit refresh interval | 7200 s | Satellite orbit data goes out of date, so the receiver downloads it again every 2 hours |
| message interval | 600 s | 10 minutes, rounded up from the 8.1 to 9.4 minute average connection interval in a study of cellular collars. <https://doaj.org/article/2ba3b86698224f2d94d423d5da6df218> |
| message size | 37 bytes | 24 bytes of data + 13 bytes of LoRaWAN overhead |
| lora spreading factor | 9 | Middle setting. Higher reaches further but takes longer to send |
| rx time per message | 0.2 s | Total listening time after each message |

Panel

| Assumption | Value | Reason |
|---|---|---|
| latitude | -37.79 degrees | Hamilton, in the middle of Waikato |
| longitude | 175.28 degrees | Hamilton, in the middle of Waikato |
| ground reflection | 0.2 fraction | Share of sunlight that grass reflects |
| shade loss | 0.30 fraction | Light lost to trees and hedges and to the cow's own head and neck |
| dirt hair loss | 0.15 fraction | Light blocked by mud, dust and hair |
| heating loss per degree | 0.004 per C | Typical silicon cell loses 0.4% of its power for each degree above 25 C |
| panel heating | 30 C | How much hotter than the air the panel gets in full sun |

Battery

| Assumption | Value | Reason |
|---|---|---|
| charging efficiency | 0.85 fraction | Share of the panel's energy that ends up in the battery. The TI BQ25570 solar charger chip reaches up to 93% (<https://ti.com/lit/gpn/BQ25570>). 85% allows for weak light and losses in the battery |
| switch off charge | 0.05 fraction | The collar switches off here to protect the battery |
| switch on charge | 0.15 fraction | A flat collar starts again once it has recharged to this level |
| age loss per year | 0.03 fraction | Capacity lost each year just by getting older |
| old battery health | 0.80 fraction | The old battery in the comparison starts with 80% of its capacity left |

Simulated fleet

| Assumption | Value | Reason |
|---|---|---|
| collars | 1000 | Size of the simulated fleet |
| collars per fault | 50 collars | For each of the 4 faults, so 20% of the fleet is faulty. Real fleets should have far fewer |
| fix time spread | 0.25 fraction | Collars differ in seconds per GPS fix. Middle value 5 s, about two thirds between 3.9 and 6.4 s |
| shade spread | 0.10 fraction | Normal collars average 30% shade, and two thirds lie between 20% and 40% |
| shade daily spread | 0.08 fraction | Shade also changes from day to day for the same cow |
| dirt low | 0.05 fraction | Cleanest collar in the fleet |
| dirt high | 0.30 fraction | Dirtiest collar in the fleet |
| oldest normal age | 3 years | Normal collars are 0 to 3 years old |
| heavy shade low | 0.75 fraction | Heavy shade fault, lightest case |
| heavy shade high | 0.95 fraction | Heavy shade fault, worst case |
| aged health low | 0.45 fraction | Aged battery fault, worst case |
| aged health high | 0.70 fraction | Aged battery fault, mildest case |
| gps stuck low | 0.15 fraction | GPS bug: extra share of the time the GPS stays on, mildest case |
| gps stuck high | 1.00 fraction | GPS bug: worst case, always on |
| battery reading noise | 1.0 points | Random error in each battery reading |
| energy reading noise | 0.05 fraction | Random error in each hourly energy reading |
| energy reading bias | 0.03 fraction | Each collar's energy sensor also reads a little high or low all the time |
| readings lost | 0.05 fraction | Single hours lost at random |
| gaps per collar | 3 gaps | Longer losses of signal per winter, 6 to 72 hours each |
| reads low min | 15 points | Wrong battery reading, reads low: smallest error |
| reads low max | 40 points | Wrong battery reading, reads low: largest error |
| drift min | 0.15 points per day | Wrong battery reading, drifts down: slowest |
| drift max | 0.40 points per day | Wrong battery reading, drifts down: fastest |
| latest fault start | 60 days | GPS bugs and wrong readings start on a random day in the first 60 days |

</details>

## Limits

- The same model makes the tuning fleet and the test fleets. Real collars will be harder to diagnose, and these scores don't say how the rules would do on them.
- A fifth of the simulated fleet is faulty. Real fleets should have far fewer faults, so false alarms would be a bigger problem.
- Each faulty collar has one fault, and all collars get the same weather.
- The battery is at air temperature, and voltage changes are not modelled.
- Nothing here has been checked against a real collar.

## Data

The hourly sunlight and air temperature come from the NASA Langley Research Center (LaRC) POWER Project, funded through the NASA Earth Science Division. The data was obtained from the [POWER Project's Hourly API](https://power.larc.nasa.gov/docs/services/api/temporal/hourly/) on 27 December 2026.
