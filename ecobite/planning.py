"""Portion planning and historical simulations, all measured in servings."""

import numpy as np


def portions(values, buffer):
    if not isinstance(buffer, int) or not 0 <= buffer <= 30:
        raise ValueError("Use an integer buffer from 0 to 30 percent.")
    return np.ceil(values * (100 + buffer) / 100).astype(int)


def plan(study, buffer):
    table = study.forecast.copy()
    table["buffer_pct"] = buffer
    table["prepare"] = portions(table.forecast, buffer)
    table["projected_surplus"] = (table.prepare - table.forecast).clip(lower=0)
    return table.sort_values(["date", "forecast"], ascending=[True, False]).reset_index(
        drop=True
    )


def simulation(study, buffer):
    test = study.backtest.loc[study.backtest.selected].copy()
    test["prepare"] = portions(test.prediction, buffer)
    delta = test.prepare - test.actual
    test["surplus"] = delta.clip(lower=0)
    test["shortfall"] = (-delta).clip(lower=0)
    return test


def report_csv(frame):
    return frame.to_csv(
        index=False, float_format="%.4f", date_format="%Y-%m-%d"
    ).encode("utf-8-sig")


def history_summary(data):
    result = (
        data.groupby("item")
        .sold.agg(["sum", "mean", "max"])
        .rename(columns={"sum": "Total sold", "mean": "Daily mean", "max": "Peak day"})
    )
    if "prepared" in data:
        prepared = data.groupby("item").prepared.sum()
        result["Unsold"] = prepared - result["Total sold"]
        result["Unsold %"] = 100 * result.Unsold / prepared.where(prepared > 0)
    return result.sort_values("Total sold", ascending=False).reset_index()


def actions(daily, history):
    top = daily.iloc[0]
    if daily.prepare.sum() == 0:
        return [
            "No portions forecast. Check the opening schedule and confirm sales records before starting a batch."
        ]
    messages = [
        f"Prioritize {top['item']} for the first batch. Plan {top.prepare} portions across service."
    ]
    if len(daily) > 1 and daily.forecast.max() > daily.forecast.min():
        low = daily.iloc[-1]
        messages.append(
            f"Stage {low['item']} in smaller batches. It has the lowest forecast at {low.forecast:.1f} portions."
        )
    if "prepared" in history:
        recent = history[history.date > history.date.max() - np.timedelta64(14, "D")]
        summary = history_summary(recent)
        worst = summary.loc[summary.Unsold.idxmax()]
        if worst.Unsold > 0:
            messages.append(
                f"Review the batch size for {worst['item']}. It had {int(worst.Unsold)} unsold portions over the last 14 days."
            )
    return messages
