# EcoBite AI 2.0

EcoBite helps a cafeteria team decide how many portions of each dish to prepare. It forecasts daily sales, shows how a safety buffer affects potential surplus and shortages, and collects student menu suggestions. The project draws on Akram Adel Rashad's university hackathon idea.

![EcoBite kitchen planner showing synthetic sales, forecasts and daily preparation quantities](screenshots/planner.png)

**The included data is entirely synthetic.** The results below describe this demo only. No real-world savings or reduction in food waste has been measured.

## Run locally

Use a 64-bit Python 3.14 installation. Tested on Windows with Python 3.14.7. From PowerShell in the repository root, run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local URL printed by Streamlit. Stop the server with Ctrl+C. The app binds to the loopback interface by default. No API key is required.

## Explore the app

- **Planner** — Choose a service date, set a 0–30% buffer and inspect a dish's history and seven-day forecast. Download the full plan and the historical buffer simulation.
- **[Sales & data](screenshots/sales.png)** — Inspect high- and low-demand items. Upload a CSV, choose **Analyze upload**, or restore the synthetic demo. A rejected file leaves the active dataset unchanged.
- **[Models](screenshots/models.png)** — Compare validation and test errors. Export per-item scores or individual test predictions.
- **[Student view](screenshots/student.png)** — Suggest a dish without entering personal details. In Staff view, open **Suggestions** to review Monday–Sunday totals and update request statuses.

For example, the included data ends on 13 December 2026. With an 8% buffer the next day has 375.8 forecast portions across six items and a prep target of 410. Rounding happens separately for each dish. The 34.2 portion difference assumes actual sales match the forecast.

## CSV format

Use the [synthetic sales file](data/synthetic_sales.csv) as a template. This excerpt illustrates the columns.

```csv
date,item,sold,prepared
2026-06-29,Chicken wrap,95,115
2026-06-29,Falafel bowl,68,96
```

- UTF-8, up to 3 MB. Include one row per item per date, covering 70–730 consecutive calendar days and 1–20 items. Use YYYY-MM-DD dates from 1900 through 2100.
- Counts must be whole numbers between 0 and 999,999. The optional prepared column must be at least sold. Omit that column entirely if unavailable. Historical leftovers then remain unknown.
- The loader trims whitespace, groups capitalization variants under the first spelling, ignores blank lines and sorts chronologically. It rejects duplicate item-dates, invalid counts, missing dates and unsupported columns. Represent genuine zero sales explicitly.
- Use aggregate sales only. Uploads stay in the Streamlit session and a reload returns to the demo. Feedback persists separately in SQLite.

## Forecast evaluation

The [demo generator](ecobite/demo.py) uses a fixed seed, weekday effects, trends, random variation and a preparation cap. It creates 1,008 observations for six dishes over 168 days.

The first 14 days provide history. Models use lagged sales, trailing means and weekday indicators. The validation window runs from 9 October through 10 November 2026. For each dish, the lowest validation MAE wins, with RMSE as a tie-breaker. Each candidate is then refit through validation and tested on 11 November through 13 December 2026. Each test prediction uses only earlier sales. Model parameters stay fixed across the test window.

Measured one-day errors in portions, pooled over **198 held-out item-days** per approach, rounded to three decimals.

| Approach | MAE | RMSE |
| --- | ---: | ---: |
| Previous seven days' mean | 17.158 | 21.324 |
| Ridge regression | 3.887 | 5.321 |
| Random forest | **3.810** | 5.316 |
| Validation winner per item | 3.833 | **5.280** |

Validation selected Ridge for five items and random forest for pasta primavera. Random forest had the lowest pooled test MAE. The selection rule stayed fixed. After evaluation the app refits each winner on all available sales. Days 2–7 use earlier predictions as inputs, so the table only describes the one-day task.

## Planning and waste estimates

For each item, the prep target is the forecast multiplied by one plus the buffer fraction, rounded up to the next whole portion. Potential surplus is target minus forecast. Historical unsold portions equal prepared minus sold. The simulation separately sums surplus and shortfall for each held-out item-day. These are planning scenarios. Recorded sales can understate demand after stockouts, and unsold portions may be reused.

## Architecture

| Component | Responsibility |
| --- | --- |
| `app.py`, `ecobite/visuals.py`, `ecobite/style.css` | Streamlit views, interactive Plotly charts and session state |
| `ecobite/data.py`, `ecobite/demo.py` | CSV validation and seeded NumPy data generation |
| `ecobite/forecast.py` | Pandas features, scikit-learn models, validation and evaluation |
| `ecobite/planning.py` | Buffer scenarios, rankings, recommendations and reports |
| `ecobite/feedback.py` | SQLite suggestion workflow and weekly summaries |
| `tests/` | Pytest coverage of data, leakage, forecasts, SQLite and app behavior |

See the [project guide](PROJECT_GUIDE.md) for implementation details, extension exercises and interview preparation.

## Test and reproduce

Run these commands from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q app.py ecobite tests
.\.venv\Scripts\python.exe -m pytest -q
```

Print the per-item scores and pooled metrics with `.\.venv\Scripts\python.exe -m ecobite.forecast`. To regenerate the checked-in synthetic CSV, run `.\.venv\Scripts\python.exe -m ecobite.demo`. The latter command replaces that sample file.

## Limitations and next steps

- Designed for local demonstrations. The two views share a device and have no authentication. Anyone with access can switch roles. Do not deploy the app as a public suggestion service.
- The unencrypted suggestion board is shared across datasets. It lives in `%LOCALAPPDATA%\EcoBiteAI\suggestions.sqlite3` on Windows. The fallback is `~/.local/share/EcoBiteAI`. Override the directory with `ECOBITE_HOME`.
- This model forecasts observed sales. Holidays, special events, promotions, food costs and capacity constraints are absent. A complete daily panel is required. A single chronological holdout gives limited evidence under changing conditions.
- Useful extensions include rolling-origin evaluation of every forecast horizon, calendar features, separate staff authentication and a pilot comparing recorded discard weights against preparation plans.

## Author and license

[Akram Adel Rashad](https://github.com/akram2008adel) · BSc Data Science & AI Engineering, Liwa University, UAE

OpenAI Codex assisted with implementation, testing, interface design and documentation. Released under the [MIT License](LICENSE).
