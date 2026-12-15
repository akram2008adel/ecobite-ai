"""Generate an entirely synthetic sales panel. Run python -m ecobite.demo."""

from pathlib import Path

import numpy as np
import pandas as pd

MENU = {
    "Chicken wrap": (94, 0.065),
    "Falafel bowl": (75, 0.025),
    "Mango smoothie": (64, -0.045),
    "Pasta primavera": (52, 0.010),
    "Greek salad": (36, 0.020),
    "Oat cookie": (30, -0.015),
}


def synthetic():
    rng = np.random.default_rng(2026)
    days = pd.date_range(end="2026-12-13", periods=168)
    rows = []
    for i, day in enumerate(days):
        attendance = [1.08, 1.15, 1.1, 1.02, 0.87, 0.43, 0.33][day.weekday()]
        for name, (base, slope) in MENU.items():
            expected = (base + i * slope) * attendance
            noise = rng.normal(0, max(3, expected * 0.085))
            demand = max(0, round(expected + noise))
            prepared = max(0, round(expected * 1.12 + rng.normal(0, 4)))
            rows.append(
                (day.strftime("%Y-%m-%d"), name, min(prepared, demand), prepared)
            )
    return pd.DataFrame(rows, columns=["date", "item", "sold", "prepared"])


if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1] / "data/synthetic_sales.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    synthetic().to_csv(destination, index=False, lineterminator="\n")
