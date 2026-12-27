"""Step 6, final test: try the locked rules on fleets they have never seen.

Test 1: a new fleet with new collars and another winter (2025, tuning used 2024).
Test 2: the same, but every fault is mild, just outside or even inside the normal
        range. Real faults start small, so this shows where the rules stop working.

The limits come from step6_find_cause.py and are not changed here.
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from step5_fleet import FAULTS, make_fleet
from step6_find_cause import LIMITS, decide, find_clues, print_score, score

FOLDER = Path(__file__).parent
TESTS = {
    "Test 1: new fleet, same fault sizes": {"seed": 2, "year": 2025},
    "Test 2: new fleet, mild faults only": {"seed": 3, "year": 2025, "changes": {
        "heavy_shade_low": 0.45, "heavy_shade_high": 0.75,
        "aged_health_low": 0.70, "aged_health_high": 0.90,
        "gps_stuck_low": 0.01, "gps_stuck_high": 0.15,
        "reads_low_min": 3, "reads_low_max": 15,
        "drift_min": 0.03, "drift_max": 0.15}},
}


def draw_scores(tables):
    """Truth against answer for both tests. The shade is the share of each row."""
    labels = ["Normal", "Heavy shade", "Aged battery", "GPS stuck on", "Wrong reading"]
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.4), sharey=True, layout="constrained")
    for ax, (name, table) in zip(axes, tables.items()):
        share = table.div(table.sum(axis=1), axis=0).to_numpy()
        ax.imshow(share, cmap="Blues", vmin=0, vmax=1)
        for (i, j), count in np.ndenumerate(table.to_numpy()):
            ax.text(j, i, count, ha="center", va="center", fontsize=10,
                    color="white" if share[i, j] > 0.55 else "black")
        ax.set_xticks(range(5), labels, rotation=35, ha="right")
        ax.set_yticks(range(5), labels)
        ax.set_title(name, loc="left", fontsize=10)
        ax.set_xlabel("What the code said")
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    axes[0].set_ylabel("Real cause (simulated)")
    return fig


def run_tests():
    limits = json.loads(LIMITS.read_text())
    tables, details = {}, []
    for name, settings in TESTS.items():
        readings, truth, _ = make_fleet(**settings)
        clues = find_clues(readings)
        answer = decide(clues, limits)
        tables[name] = score(answer, truth["fault"])
        details.append(clues.join(truth).assign(answer=answer, test=name))
    return tables, pd.concat(details)


if __name__ == "__main__":
    tables, details = run_tests()
    for name, table in tables.items():
        print(f"\n{name}")
        print_score(table)
    details[["test", "fault", "answer"]].to_csv(FOLDER / "data" / "step6_test_answers.csv")

    picture = FOLDER / "step6_final_test.png"
    draw_scores(tables).savefig(picture, dpi=200)
    print(f"\nChart saved to {picture}")
    plt.show()  # opens the chart in a window. Close it to finish the script
