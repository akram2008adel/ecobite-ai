# How EcoBite AI 2.0 works

## Start with the kitchen decision

A cafeteria needs a daily preparation target for each dish. The app estimates sales in portions. Staff choose a safety buffer to balance leftovers against the risk of running short. On the first demo forecast day, the chicken wrap forecast is about 105.25 servings. An 8% buffer gives 113.67, rounded up to **114 wraps**. If the team sells 110, four are unsold. Determining how many were discarded requires another observation.

Follow this example from the Planner to Models. Find Chicken wrap and compare its validation and test MAE. Ridge wins validation for this dish. Random forest happens to have lower test MAE. Changing the choice after seeing test results would make the test set part of the decision and weaken the evaluation.

## Code map

| File | Purpose |
| --- | --- |
| `app.py` | Controls the two views. Loads a dataset, holds results in session state and delegates to planner, historical, performance, student and suggestions. |
| `ecobite/__init__.py` | Defines the importable package. |
| `ecobite/demo.py` | Rebuilds the six-item synthetic sales panel with a seeded NumPy generator. |
| `data/synthetic_sales.csv` | Complete synthetic example loaded at startup. |
| `ecobite/data.py` | Normalizes headers and dish names, validates counts and checks that every item has every date. |
| `ecobite/forecast.py` | Constructs past-only features, fits candidates, compares errors and produces a Study object. Its command-line entry point prints metrics. |
| `ecobite/planning.py` | Converts demand to portions, estimates surplus, simulates historical trade-offs, ranks products and creates CSV reports. |
| `ecobite/feedback.py` | Creates the SQLite table, inserts requests, updates review states and groups requests by week. |
| `ecobite/visuals.py`, `ecobite/style.css` | Interactive figures, cards, responsive layouts and safe rendering of dish names. |
| `.streamlit/config.toml` | Theme, loopback address and upload limit. |
| `tests/conftest.py` | Session-scoped fixtures reuse the dataset and model run across tests. |
| `tests/test_data.py`, `tests/test_forecast.py` | Input boundaries, reproducibility, leakage checks, metrics and planning arithmetic. |
| `tests/test_board.py`, `tests/test_app.py` | Database reopening, dates, moderation and Streamlit staff/student behavior. |
| `requirements.txt`, `pytest.ini` | Dependency versions and test configuration. |
| `screenshots/`, `README.md` | Genuine app views, installation, examples, limitations and benchmark. |
| `.gitignore`, `.gitattributes`, `LICENSE` | Keep local files private, normalize checked-in text and define MIT reuse terms. |

## Python and data analysis

- The CSV reader works on an in-memory text stream. Rows with invalid counts stop processing before the active dataset changes. After rejecting duplicate keys, the completeness check compares row count against the calendar span multiplied by the number of dishes.
- Pandas groups by dish and computes sales totals, means and peaks. When the denominator is zero, the unsold percentage stays undefined. A missing prepared column disables historical leftover calculations.
- NumPy arrays hold numeric features and predictions. Slicing `y[t-14:t]` excludes the target because the right boundary is open. List comprehensions build one feature row per day.
- The Study dataclass keeps forecasts, scores, historical predictions and split dates together. Changing the buffer reuses this object. Uploading a new dataset replaces it only after validation and model evaluation.
- Escaping user-supplied labels keeps them separate from HTML markup. SQL placeholders bind inputs as values. No fitted model files or arbitrary serialized uploads are accepted.

## Forecasting methodology

1. **Construct a target.** For each item and day, predict the recorded quantity sold. The synthetic generator caps sales by the prepared supply. A sellout can hide some willingness to buy.
2. **Build features.** Use sales 1, 7 and 14 days earlier, the preceding 7- and 14-day means, and seven weekday flags. Prepared quantities never enter the model. The first 14 rows supply history.
3. **Split by calendar day.** Each of the last two windows has floor(number of days / 5) dates. In the demo, 168 dates yield 14 warm-up days, 88 initial training targets, 33 validation targets and 33 test targets per item.
4. **Fit three candidates.** The baseline averages the prior week. Ridge uses a scaler fitted on training features and an L2 penalty of 4. The random forest averages 60 trees, with at least three training observations per leaf and a fixed seed of 42. Clip negative predictions to zero.
5. **Choose before testing.** Compare validation MAE, then RMSE for ties. Exact ties favor the first listed candidate. Refit each candidate using training and validation before testing. Keep fitted parameters fixed during the test period. Yesterday's observed sales are available for today's one-day forecast.
6. **Measure performance.** MAE is the average absolute prediction error. RMSE is the square root of the average squared error. For errors of 1 and 3, MAE is 2 and RMSE is about 2.24. Pooled RMSE is recalculated across residuals. Averaging item RMSE values would produce a different statistic.
7. **Deploy the chosen model locally.** Refit each winner on all observed data. Append each new prediction to the history for the following day. The seven-day output is recursive, so uncertainty can build up. A separate multi-horizon backtest would be needed to quantify it.
8. **Simulate a policy.** For each test item-day, round the buffered prediction up. Count positive target-minus-sales as surplus and negative differences as shortfall. Summing these separately avoids canceling leftover wraps against missing salads.

## Database and privacy

SQLite stores the suggestion board. The suggestions table contains an autoincrementing integer ID, ISO creation date, dish name, optional note and status. New requests start as New and may be marked Reviewing, Planned or Archived. Week queries include Monday and exclude the next Monday. A case-insensitive group counts similar spellings. The count represents submissions, with no attempt to identify unique people.

The sales panel and fitted results live in the Streamlit session. Reloading restores the packaged demo. The local suggestion database survives reloads. There is no login or access control. Keep real personal data out of this teaching project.

## Extend the project

1. Add a seasonal baseline using the same weekday last week. Register it in MODELS, implement its prediction and write a test using seven-day repeating sales.
2. Build a rolling-origin backtest. For each cutoff, refit on earlier dates, recursively predict a week and score horizons 1 through 7 separately. Reserve a fresh final holdout when retuning.
3. Add a holiday indicator only if staff can know it at prediction time. Compare against the original setup using identical splits.
4. Add a measured discard column in a separate table. Track unsold, donated and discarded portions independently before estimating any savings. Protect staff routes and define retention rules before network deployment.

## Ten interview questions

1. **Why use a moving average?** It gives a simple reference that adapts to recent volume. A more complex method must earn its place on held-out data.
2. **Why avoid a random split?** Random dates can put later observations into training and earlier ones into evaluation, breaking the forecasting timeline.
3. **What prevents feature leakage?** The sales slice ends before the target, calendar weekdays are known in advance and the scaler is fitted only on the relevant training block.
4. **Why two evaluation windows?** Validation chooses the model. The later test block estimates the performance of that fixed choice.
5. **What is the difference between Ridge and random forest?** Ridge fits a regularized linear relationship. A forest averages decision trees and can capture interactions and nonlinear effects.
6. **What does an MAE of 3.83 mean here?** Across the synthetic test item-days the selected forecasts were off by about 3.83 portions on average in absolute terms. It is measured in portions, with no percentage interpretation.
7. **Why might a validation winner lose on test MAE?** Noise, changing behavior and a short sample can alter rankings. The test remains informative because selection was fixed beforehand.
8. **Can we infer demand on a sellout day?** Recorded sales are a lower bound when stock ran out. Time-of-stockout logs or unfilled orders would improve estimation.
9. **Why round up each item separately?** A fraction of one menu item cannot meet demand for a different item. Whole portions also simplify kitchen preparation.
10. **Does a smaller simulated surplus prove less waste?** No. Waste requires observed discard data and a fair comparison across similar conditions. A smaller buffer may also create shortages.

## CV description

Developed EcoBite AI 2.0, a Streamlit cafeteria planning app comparing Ridge regression and random forests against a seven-day average. Implemented chronological evaluation, item-level model selection, weekly preparation forecasts, surplus simulations and SQLite feedback. Achieved 3.83 MAE and 5.28 RMSE in portions across 198 held-out synthetic item-days.
