# Assumptions and limits

The collars in this project are simulated. No company's product or data is used, and no readings come from real animals. The weather is real, from NASA POWER, which estimates it from satellites and weather models. A few inputs, such as the number of warning sounds a day, are averages from published cattle studies.

The model has 70 inputs. 45 of them are my assumptions. The rest come from datasheets for similar parts or from published figures, and each one has its source below. The code reads the same numbers from the `data` folder, so changing a value there changes the model.

## Step 1: energy used by the collar

| Input | Value | Type | Source or reason |
|---|---|---|---|
| supply voltage | 3.0 V | assumption | Common supply for all parts. Most of the datasheet currents below are quoted at 3 V |
| converter efficiency | 0.90 fraction | assumption | Typical for a small buck converter between battery and electronics |
| mcu sleep current | 3.16 uA | datasheet | Nordic nRF52840, System ON, full RAM kept, wake on RTC. <https://docs.nordicsemi.com/bundle/ps_nrf52840/page/_tmp/nrf52840/autodita/CURRENT/parameters.i_sleep.html> |
| mcu active current | 3328 uA | datasheet | Nordic nRF52840, 52 uA/MHz x 64 MHz. <https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/keyfeatures_html5.html> |
| mcu awake fraction | 0.02 fraction | assumption | Processor awake 2% of the day to read sensors and run its code |
| radio sleep current | 0.6 uA | datasheet | Semtech SX1262, sleep, settings kept, Table 3-5. <https://datasheet.chipsmall.com/SX1262IMLTRT/249951.pdf> |
| gps standby current | 46.12 uA | datasheet | u-blox MAX-M10S, software standby, 46 uA + 0.12 uA at 3.3 V, Table 17. <https://content.u-blox.com/sites/default/files/MAX-M10S_DataSheet_UBX-20035208.pdf> |
| gps on current | 12.2 mA | datasheet | u-blox MAX-M10S, GPS+Galileo, startup to first fix, 10 mA + 2.2 mA, Table 15. Same datasheet |
| gps fix interval | 60 s | published study | Collars in a heifer study used 1-minute positions. Animal 19 (2025) 101600. <https://literatur.thuenen.de/digbib_extern/dn069965.pdf> |
| gps fix time | 5 s | assumption | Datasheet hot start is 1 s with a strong simulated signal. 5 s allows for a moving neck and a poor sky view |
| gps orbit refresh interval | 7200 s | assumption | Satellite orbit data goes out of date, so the receiver downloads it again every 2 hours |
| gps orbit refresh time | 28 s | datasheet | u-blox MAX-M10S cold start time, GPS+Galileo, Table 2. Used as the length of one download |
| radio tx current | 118 mA | datasheet | Semtech SX1262 at +22 dBm. <https://cdn.sparkfun.com/assets/f/f/b/4/2/SX1262_AN-Recommendations_for_Best_Performance.pdf> |
| radio rx current | 4.6 mA | datasheet | Semtech SX1262, LoRa 125 kHz receive, Table 3-5. <https://datasheet.chipsmall.com/SX1262IMLTRT/249951.pdf> |
| message interval | 600 s | assumption | 10 minutes, rounded up from the 8.1 to 9.4 minute average connection interval in a study of cellular collars. <https://doaj.org/article/2ba3b86698224f2d94d423d5da6df218> |
| message size | 37 bytes | assumption | 24 bytes of data + 13 bytes of LoRaWAN overhead |
| lora spreading factor | 9 | assumption | Middle setting. Higher reaches further but takes longer to send |
| rx time per message | 0.2 s | assumption | Total listening time after each message |
| motion sensor current | 8.5 uA | datasheet | ST LIS2DW12, 25 Hz, low-power mode 4, at 1.8 V. AN5038 Table 7. <https://www.st.com/resource/en/application_note/an5038-lis2dw12-alwayson-3d-accelerometer-stmicroelectronics.pdf> |
| buzzer current | 30 mA | datasheet | Same Sky CMI-1295-85T, 3 V, 85 dB at 10 cm. <https://www.digikey.com.br/en/products/detail/same-sky-formerly-cui-devices/CMI-1295-85T/21700787> |
| vibration current | 58 mA | datasheet | Precision Microdrives 310-103, 3 V, typical. <https://precisionmicrodrives.com/cdn/catalog_product/89437681-576e-46e1-97cf-5ae185adeb1c/310-103-datasheet.pdf> |
| cues per day | 5.9 per day | published study | Average warning sounds per heifer per day (standard deviation 8.2). Animal 19 (2025) 101600 |
| cue time | 4.5 s | published study | Average length of one warning sound (standard deviation 3.0). Same study. Vibration is assumed to run for the same time |

- The radio is a LoRa radio. A cellular modem would use a different amount.
- The motion sensor current is quoted at 1.8 V and used at 3 V.
- The electric pulse that virtual fencing collars can give is left out.
- Energy use is spread evenly over the day.

## Step 2: energy from the panel

| Input | Value | Type | Source or reason |
|---|---|---|---|
| latitude | -37.79 degrees | assumption | Hamilton, in the middle of Waikato |
| longitude | 175.28 degrees | assumption | Hamilton, in the middle of Waikato |
| panel peak power | 0.33 W | datasheet | Voltaic P121, 52 x 52 mm, power in full test sunlight (1000 W/m2, cell at 25 C). <https://www.sparkfun.com/products/18723> |
| panel tilt | 30 degrees | published study | Tilt from horizontal on a cattle tracker. Schulthess et al. 2023. <https://arxiv.org/html/2406.06245v1> |
| ground reflection | 0.2 fraction | assumption | Share of sunlight that grass reflects |
| shade loss | 0.30 fraction | assumption | Light lost to trees and hedges and to the cow's own head and neck |
| dirt hair loss | 0.15 fraction | assumption | Light blocked by mud, dust and hair |
| heating loss per degree | 0.004 per C | assumption | Typical silicon cell loses 0.4% of its power for each degree above 25 C |
| panel heating | 30 C | assumption | How much hotter than the air the panel gets in full sun |

- Weather: NASA POWER hourly data for one point in Waikato, 2021 to 2025. It covers a wide area, so local cloud and hills are not in it.
- The panel is averaged over 8 compass directions, because a cow turns during the day. The tilt never changes.
- Light from the sky is taken as equally bright in all directions.

## Step 3: battery

| Input | Value | Type | Source or reason |
|---|---|---|---|
| battery capacity | 500 mAh | datasheet | PKCELL LP503035, typical capacity (450 mAh guaranteed). <https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/7155/LP503035.pdf> |
| battery voltage | 3.7 V | datasheet | Same datasheet, nominal voltage. Energy = 500 mAh x 3.7 V = 1850 mWh |
| charging efficiency | 0.85 fraction | assumption | Share of the panel's energy that ends up in the battery. The TI BQ25570 solar charger chip reaches up to 93% (<https://ti.com/lit/gpn/BQ25570>). 85% allows for weak light and losses in the battery |
| switch off charge | 0.05 fraction | assumption | The collar switches off here to protect the battery |
| switch on charge | 0.15 fraction | assumption | A flat collar starts again once it has recharged to this level |
| min charging temp | 0 C | datasheet | PKCELL LP503035, charging range 0 to 45 C |
| capacity at minus 10 | 0.60 fraction | datasheet | PKCELL LP503035, at least 300 of 500 mAh at -10 C. I draw a straight line from there to 100% at 25 C |
| self discharge per month | 0.05 fraction | published range | 1-2% for the cell plus 3% for its safety circuit. <https://batteryuniversity.com/article/elevating-self-discharge> |
| age loss per year | 0.03 fraction | assumption | Capacity lost each year just by getting older |
| age loss per full cycle | 0.000667 fraction | datasheet | PKCELL LP503035, 20% lost after 300 full cycles, shared equally over the cycles |
| old battery health | 0.80 fraction | assumption | The old battery in the comparison starts with 80% of its capacity left |

- The battery is at air temperature. The warmth of the cow is ignored.
- The loss of capacity in the cold is a straight line between two points, 25 °C and -10 °C, and the -10 °C point is the datasheet's guaranteed minimum.
- Energy is counted at the nominal 3.7 V. Voltage changes during use are not modelled.

## Step 4: which change helps most

- Each change is 25%, one at a time, with everything else fixed.
- Cutting 80% shade by a quarter doubles the light on the panel, so the shade result is not a like-for-like comparison with the others.
- The ranking depends on the assumed 5 seconds per GPS fix. At 2 seconds, a bigger battery comes just ahead of the GPS change on the normal collar.
- For a collar that already goes flat, lowest charge is not a useful measure. Flat days are better.

## Step 5: simulated fleet

| Input | Value | Type | Source or reason |
|---|---|---|---|
| collars | 1000 | assumption | Size of the simulated fleet |
| collars per fault | 50 collars | assumption | For each of the 4 faults, so 20% of the fleet is faulty. Real fleets should have far fewer |
| fix time spread | 0.25 fraction | assumption | Collars differ in seconds per GPS fix. Middle value 5 s, about two thirds between 3.9 and 6.4 s |
| shade spread | 0.10 fraction | assumption | Normal collars average 30% shade, and two thirds lie between 20% and 40% |
| shade daily spread | 0.08 fraction | assumption | Shade also changes from day to day for the same cow |
| dirt low | 0.05 fraction | assumption | Cleanest collar in the fleet |
| dirt high | 0.30 fraction | assumption | Dirtiest collar in the fleet |
| panel tolerance | 0.10 fraction | datasheet | Voltaic P121 power tolerance +/-10%. <https://www.sparkfun.com/products/18723> |
| capacity low | 450 mAh | datasheet | PKCELL LP503035 guaranteed capacity |
| capacity high | 500 mAh | datasheet | PKCELL LP503035 typical capacity |
| oldest normal age | 3 years | assumption | Normal collars are 0 to 3 years old |
| heavy shade low | 0.75 fraction | assumption | Heavy shade fault, lightest case |
| heavy shade high | 0.95 fraction | assumption | Heavy shade fault, worst case |
| aged health low | 0.45 fraction | assumption | Aged battery fault, worst case |
| aged health high | 0.70 fraction | assumption | Aged battery fault, mildest case |
| gps stuck low | 0.15 fraction | assumption | GPS bug: extra share of the time the GPS stays on, mildest case |
| gps stuck high | 1.00 fraction | assumption | GPS bug: worst case, always on |
| battery reading noise | 1.0 points | assumption | Random error in each battery reading |
| energy reading noise | 0.05 fraction | assumption | Random error in each hourly energy reading |
| energy reading bias | 0.03 fraction | assumption | Each collar's energy sensor also reads a little high or low all the time |
| readings lost | 0.05 fraction | assumption | Single hours lost at random |
| gaps per collar | 3 gaps | assumption | Longer losses of signal per winter, 6 to 72 hours each |
| reads low min | 15 points | assumption | Wrong battery reading, reads low: smallest error |
| reads low max | 40 points | assumption | Wrong battery reading, reads low: largest error |
| drift min | 0.15 points per day | assumption | Wrong battery reading, drifts down: slowest |
| drift max | 0.40 points per day | assumption | Wrong battery reading, drifts down: fastest |
| latest fault start | 60 days | assumption | GPS bugs and wrong readings start on a random day in the first 60 days |

- A fifth of the fleet is faulty. Real fleets should have far fewer faults, which makes false alarms a bigger problem than it looks here.
- Each faulty collar has one fault. Real collars can have two at once.
- All collars get the same weather, as if they were on one farm.
- Every collar uses the same GPS and message intervals.
- Each collar can measure its battery level, the energy charged, the energy used and the temperature.
- Temperature readings have a random error of 0.5 °C.

## Step 6: finding the cause

- The rules only know the four faults in the simulation. A new kind of fault would be called normal or given the wrong name.
- The same model makes the tuning fleet and the test fleets, so the scores say how the rules do on this simulation. Real collars will be harder.
- The limits were chosen on one fleet (winter 2024) and locked before the tests (winter 2025):

| Clue | Rule | Answer |
|---|---|---|
| Days on which the battery level never moves | above 31 days | wrong battery reading |
| Highest weekly energy use | above 261 mWh a day | GPS stuck on |
| Morning charging against the middle of the fleet | below 0.53 | heavy shade |
| Distance from 100% when the battery is full | above 6.2 points | wrong battery reading |
| Battery size measured at night | below 361 mAh | aged battery |

## Step 7: firmware experiment

- The update changes only the time between GPS fixes, from 60 to 75 seconds, from 1 June. It does not repair a stuck GPS.
- The two measures and the main comparison were fixed before the experiment ran.
- A plain coin toss made the two halves, so the faults are not split evenly between them (19 heavily shaded collars got the update and 31 did not).
- Grouping by fault uses the hidden answers, which a real company would not have.
- Step 4 predicted the effect for a collar with 30% shade and one with 80% shade. Other collars gain different amounts.
