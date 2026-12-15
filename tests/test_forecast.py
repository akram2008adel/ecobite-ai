import numpy as np
import pandas as pd
import pytest

from ecobite.forecast import BASELINE, MODELS, design, evaluate, pooled
from ecobite.planning import (
    actions,
    history_summary,
    plan,
    portions,
    report_csv,
    simulation,
)


def test_features_exclude_target_and_future(sales):
    first = sales[sales.item == "Chicken wrap"].copy()
    x, _ = design(first)
    changed = first.copy()
    changed.iloc[30:, changed.columns.get_loc("sold")] = 99999
    perturbed, _ = design(changed)
    np.testing.assert_array_equal(x[:17], perturbed[:17])
    assert x[16, 3] == pytest.approx(first.sold.iloc[23:30].mean())
    assert x[16, 1] == first.sold.iloc[23]


def test_holdout_is_chronological(study, sales):
    assert study.validation_start == pd.Timestamp("2026-10-09")
    assert study.test_start == pd.Timestamp("2026-11-11")
    assert study.backtest.date.min() == study.test_start
    assert study.backtest.date.max() == sales.date.max()
    assert study.forecast.date.min() == sales.date.max() + pd.Timedelta(days=1)
    assert len(study.forecast) == 42
    assert study.forecast.forecast.min() >= 0
    assert set(study.scores.model) == set(MODELS)
    for _, scores in study.scores.groupby("item"):
        best = scores.sort_values(
            ["validation_mae", "validation_rmse"], kind="stable"
        ).iloc[0]
        assert scores.selected.sum() == 1
        assert best.selected


def test_future_changes_do_not_affect_selection_or_prior_predictions(sales, study):
    frame = sales[sales.item == "Falafel bowl"].copy()
    frame.loc[frame.date == frame.date.max(), ["sold", "prepared"]] = [999, 999]
    changed = evaluate(frame)
    original = study.backtest[study.backtest.item == "Falafel bowl"].reset_index(
        drop=True
    )
    np.testing.assert_allclose(original.prediction, changed.backtest.prediction)
    assert original.selected.equals(changed.backtest.selected)
    assert not original.actual.equals(changed.backtest.actual)


def test_baseline_and_pooled_metrics(study, sales):
    base = study.backtest[study.backtest.model == BASELINE].iloc[0]
    observed = sales[(sales.item == base["item"]) & (sales.date < base.date)].tail(7)
    assert base.prediction == pytest.approx(observed.sold.mean())
    rows = study.backtest[study.backtest.selected]
    residuals = rows.actual - rows.prediction
    result = pooled(study).iloc[-1]
    assert result.Predictions == 198
    assert result.MAE == pytest.approx(residuals.abs().mean())
    assert result.RMSE == pytest.approx(np.sqrt((residuals**2).mean()))


def test_repeatable_predictions(sales, study):
    rerun = evaluate(sales)
    pd.testing.assert_frame_equal(study.forecast, rerun.forecast)
    pd.testing.assert_frame_equal(study.scores, rerun.scores)


def test_zero_sales_and_ties(sales):
    empty_demand = sales[sales.item == "Oat cookie"].assign(sold=0, prepared=0)
    result = evaluate(empty_demand)
    assert result.forecast.forecast.sum() == 0
    assert result.forecast.model.unique().tolist() == [BASELINE]
    assert history_summary(empty_demand)["Unsold %"].isna().all()
    assert "No portions" in actions(plan(result, 8).head(1), empty_demand)[0]


def test_plan_exports_and_tradeoff(study, sales):
    np.testing.assert_array_equal(
        portions(np.array([0, 1, 25, 100]), 8), [0, 2, 27, 108]
    )
    daily = plan(study, 8)
    assert (daily.prepare >= daily.forecast).all()
    assert (daily.projected_surplus >= 0).all()
    assert len(actions(daily.iloc[:6], sales)) == 3
    assert len(actions(daily.iloc[:1], sales.drop(columns="prepared"))) == 1
    low, high = simulation(study, 0), simulation(study, 30)
    assert high.surplus.sum() >= low.surplus.sum()
    assert high.shortfall.sum() <= low.shortfall.sum()
    data = report_csv(daily).decode("utf-8-sig")
    assert (
        len(data.splitlines()) == 43 and "buffer_pct,prepare,projected_surplus" in data
    )


@pytest.mark.parametrize("bad", [-1, 31, 5.5])
def test_invalid_buffer(bad, study):
    with pytest.raises(ValueError):
        plan(study, bad)
