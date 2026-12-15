"""Per-item chronological validation, rolling one-day evaluation, then refit."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

BASELINE = "7-day average"
RIDGE = "Ridge"
FOREST = "Random forest"
MODELS = [BASELINE, RIDGE, FOREST]
LOOKBACK = 14
HORIZON = 7


@dataclass
class Study:
    forecast: pd.DataFrame
    scores: pd.DataFrame
    backtest: pd.DataFrame
    validation_start: pd.Timestamp
    test_start: pd.Timestamp


def features(past, weekday):
    """Only the trailing 14 observations ending at t-1 and t's known weekday."""
    return [
        past[-1],
        past[-7],
        past[-14],
        np.mean(past[-7:]),
        np.mean(past[-14:]),
        *[int(weekday == d) for d in range(7)],
    ]


def design(sales):
    y = sales.sold.to_numpy(dtype=float)
    weekdays = sales.date.dt.day_of_week.to_numpy()
    x = np.array(
        [features(y[t - LOOKBACK : t], weekdays[t]) for t in range(LOOKBACK, len(y))]
    )
    return x, y[LOOKBACK:]


def fit(name, x, y):
    if name == BASELINE:
        return None
    if name == RIDGE:
        model = make_pipeline(StandardScaler(), Ridge(alpha=4.0))
    elif name == FOREST:
        model = RandomForestRegressor(
            n_estimators=60, min_samples_leaf=3, random_state=42, n_jobs=1
        )
    else:
        raise ValueError("Unknown model.")
    return model.fit(x, y)


def predict(model, x):
    # Column 3 is the mean of the seven previous observed or forecast days.
    values = x[:, 3] if model is None else model.predict(x)
    return np.maximum(0, values)


def errors(actual, predicted):
    return float(mean_absolute_error(actual, predicted)), float(
        root_mean_squared_error(actual, predicted)
    )


def evaluate(sales):
    """Input must have passed load_sales. The last two fifths are separate windows."""
    days = sales.date.nunique()
    block = days // 5
    dates = sales.date.drop_duplicates().sort_values().to_list()
    val_start, test_start = dates[-2 * block], dates[-block]
    forecasts, scores, backtests = [], [], []
    for item, frame in sales.sort_values("date").groupby("item"):
        x, y = design(frame)
        validation = {}
        for name in MODELS:
            model = fit(name, x[: -2 * block], y[: -2 * block])
            pred = predict(model, x[-2 * block : -block])
            validation[name] = errors(y[-2 * block : -block], pred)
        # Rank by validation MAE, then RMSE. Exact ties favor the simpler first model.
        winner = min(MODELS, key=validation.get)
        for name in MODELS:
            model = fit(name, x[:-block], y[:-block])
            pred = predict(model, x[-block:])
            mae, rmse = errors(y[-block:], pred)
            scores.append((item, name, *validation[name], mae, rmse, name == winner))
            for day, actual, estimate in zip(dates[-block:], y[-block:], pred):
                backtests.append((day, item, name, actual, estimate, name == winner))

        model = fit(winner, x, y)
        history = frame.sold.to_list()
        for step in range(1, HORIZON + 1):
            day = dates[-1] + pd.Timedelta(days=step)
            inputs = np.array([features(history, day.weekday())])
            estimate = float(predict(model, inputs)[0])
            forecasts.append((day, item, winner, estimate))
            history.append(estimate)
    return Study(
        pd.DataFrame(forecasts, columns=["date", "item", "model", "forecast"]),
        pd.DataFrame(
            scores,
            columns=[
                "item",
                "model",
                "validation_mae",
                "validation_rmse",
                "test_mae",
                "test_rmse",
                "selected",
            ],
        ),
        pd.DataFrame(
            backtests,
            columns=["date", "item", "model", "actual", "prediction", "selected"],
        ),
        val_start,
        test_start,
    )


def pooled(study):
    rows = []
    for name in [*MODELS, "Selected per item"]:
        frame = study.backtest
        sample = (
            frame[frame.selected]
            if name == "Selected per item"
            else frame[frame.model == name]
        )
        rows.append((name, *errors(sample.actual, sample.prediction), len(sample)))
    return pd.DataFrame(rows, columns=["Approach", "MAE", "RMSE", "Predictions"])


if __name__ == "__main__":
    from pathlib import Path

    from .data import load_sales

    data = load_sales(
        (Path(__file__).resolve().parents[1] / "data/synthetic_sales.csv").read_bytes()
    )
    study = evaluate(data)
    print(
        "Validation starts",
        study.validation_start.date(),
        "Test starts",
        study.test_start.date(),
    )
    print(study.scores.to_string(index=False))
    print(pooled(study).to_string(index=False))
