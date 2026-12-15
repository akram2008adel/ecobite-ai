"""EcoBite AI 2.0 • local Streamlit entry point."""

import os
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from ecobite import visuals as ui
from ecobite.data import load_sales
from ecobite.feedback import STATES, Board, monday, summary
from ecobite.forecast import evaluate, pooled
from ecobite.planning import actions, history_summary, plan, report_csv, simulation

ROOT = Path(__file__).resolve().parent
BASE = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share"))
HOME = Path(os.environ.get("ECOBITE_HOME", BASE / "EcoBiteAI"))
DEMO = ROOT / "data/synthetic_sales.csv"


def load_data(payload, label):
    sales = load_sales(payload)
    with st.spinner("Comparing forecasts for each menu item…"):
        study = evaluate(sales)
    st.session_state.dataset = (sales, study, label)
    for key in ["dish", "forecast_day", "comparison", "history_item"]:
        st.session_state.pop(key, None)


def planner(sales, study, label):
    title, calendar, control = st.columns([2.3, 1, 0.84], vertical_alignment="center")
    with title:
        ui.heading("Kitchen planner", label, sales.date.max())
    days = sorted(study.forecast.date.unique())
    selected = calendar.selectbox(
        "Service date",
        days,
        format_func=lambda day: pd.Timestamp(day).strftime("%a, %d %b %Y"),
        key="forecast_day",
    )
    buffer = control.number_input(
        "Safety buffer (%)",
        min_value=0,
        max_value=30,
        value=st.session_state.get("chosen_buffer", 8),
        step=1,
        key="safety",
    )
    st.session_state.chosen_buffer = buffer
    forecasts = plan(study, buffer)
    daily = forecasts.loc[forecasts.date == selected]
    expected = daily.forecast.sum()
    extra = daily.projected_surplus.sum()
    recent = sales[sales.date > sales.date.max() - pd.Timedelta(days=7)]
    if "prepared" in recent:
        unsold = (recent.prepared - recent.sold).sum()
        past = f"{unsold:,}"
        caption = "Unsold in prior 7 sales days"
    else:
        past = "—"
        caption = "Add prepared counts to CSV"
    cards = [
        ("Forecast demand", f"{expected:,.1f}", "Expected portions", "↗"),
        (
            "Prep target",
            f"{daily.prepare.sum():,}",
            f"Portions with {buffer}% buffer",
            "+",
            True,
        ),
        ("Potential surplus", f"{extra:,.1f}", "If demand meets forecast", "≈"),
        ("Past leftovers", past, caption, "↺"),
    ]
    for column, values in zip(st.columns(4), cards):
        column.html(ui.card(*values))
    left, right = st.columns([1.48, 1])
    with left.container(key="chart"):
        head, pick = st.columns([1.18, 1], vertical_alignment="center")
        head.html(
            '<div class="title">Demand forecast</div><div class="small">21 observed days · 7 projected</div>'
        )
        dish = pick.selectbox(
            "Forecast item",
            sorted(sales.item.unique()),
            key="dish",
            label_visibility="collapsed",
        )
        history = sales.loc[sales.item == dish]
        future = forecasts.loc[forecasts.item == dish].sort_values("date")
        ui.demand_chart(history, future)
        st.html(
            f'<div class="between">{ui.legend("Units sold", "Forecast")}<span class="tag green">{future.model.iloc[0]}</span></div>'
        )
    with right.container(key="prep"):
        st.html(
            f'<div class="between"><div class="title">Prep by item</div><span class="tag">{len(daily)} {"dish" if len(daily) == 1 else "dishes"}</span></div>'
            f'<div class="small">Portions for {pd.Timestamp(selected):%A, %d %B}</div>'
        )
        ui.quantities(daily)
        st.download_button(
            "Export 7-day plan",
            report_csv(forecasts),
            "preparation.csv",
            "text/csv",
            icon=":material/download:",
            width="stretch",
        )
    ui.tips(actions(daily, sales))
    st.caption(
        "Day one uses observed sales. Days 2–7 reuse forecasts and carry more uncertainty. Potential surplus assumes sales match the forecast."
    )
    with st.container(key="sim"):
        st.html('<div class="title">Buffer trade-off</div>')
        sim = simulation(study, buffer)
        st.write(
            f"Applying the current buffer to the one-day test predictions would have left "
            f"**{int(sim.surplus.sum()):,} extra portions** and **{int(sim.shortfall.sum()):,} portions short** across {sim.date.nunique()} days."
        )
        st.caption(
            "Each dish and date is evaluated separately against recorded sales. Stockouts can hide unmet demand."
        )
        st.download_button(
            "Download simulation", report_csv(sim), "simulation.csv", "text/csv"
        )
    with st.expander("Daily forecast details"):
        st.dataframe(
            daily.round({"forecast": 2, "projected_surplus": 2}),
            hide_index=True,
            width="stretch",
        )


def historical(sales, label):
    ui.heading("Sales & data", label, sales.date.max())
    with st.expander("Upload sales CSV or restore the demo", expanded=True):
        st.caption(
            "Use UTF-8 with date, item, sold and optionally prepared. Include 70–730 consecutive days for each of 1–20 items. Up to 3 MB."
        )
        file = st.file_uploader(
            "Daily sales CSV", type="csv", label_visibility="collapsed"
        )
        use, sample, reset = st.columns(3)
        run = use.button(
            "Analyze upload", type="primary", disabled=file is None, width="stretch"
        )
        sample.download_button(
            "Synthetic sample",
            DEMO.read_bytes(),
            "synthetic_sales.csv",
            "text/csv",
            width="stretch",
        )
        if reset.button("Restore demo", width="stretch"):
            load_data(DEMO.read_bytes(), "Synthetic demo")
            st.rerun()
        if run:
            try:
                payload = file.getvalue()
                source = (
                    "Synthetic demo"
                    if payload == DEMO.read_bytes()
                    else "Uploaded sales"
                )
                load_data(payload, source)
                st.rerun()
            except ValueError as error:
                st.error(f"{error} The current dataset is unchanged.")
        st.caption(
            "Your upload stays in this browser session. Reloading restores the demo. Use menu totals only and omit personal data."
        )
    with st.container(key="hist"):
        title, pick = st.columns([2, 1])
        title.html('<div class="title">Daily sales history</div>')
        dish = pick.selectbox(
            "Sales item",
            [None, *sorted(sales.item.unique())],
            format_func=lambda item: item if item is not None else "All dishes",
            key="history_item",
            label_visibility="collapsed",
        )
        group = sales if dish is None else sales[sales.item == dish]
        daily = group.groupby("date", as_index=False).sum(numeric_only=True)
        if "prepared" in daily:
            st.html(ui.legend("Prepared", "Sold"))
        ui.sales_chart(daily)
        st.caption(f"{len(daily)} days · {int(daily.sold.sum()):,} portions sold")
    st.subheader("Demand ranking")
    st.dataframe(history_summary(sales).round(2), hide_index=True, width="stretch")
    st.caption(
        "Unsold portions equal prepared minus sold. This does not establish how much food was discarded."
    )


def performance(sales, study, label):
    ui.heading("Model comparison", label, sales.date.max())
    st.caption(
        f"Validation from {study.validation_start:%d %b %Y} · Unseen test dates from {study.test_start:%d %b %Y} · Lower errors are better."
    )
    left, right = st.columns([1, 1.1])
    with left.container(key="metrics"):
        st.html(
            '<div class="title">Pooled test errors</div><div class="small">Portions per item per day</div>'
        )
        st.dataframe(pooled(study).round(3), hide_index=True, width="stretch")
        st.caption(
            "MAE averages absolute errors. RMSE gives larger errors more weight. Selected per item uses validation winners only."
        )
        st.download_button(
            "Export model scores",
            report_csv(study.scores),
            "model_scores.csv",
            "text/csv",
            width="stretch",
        )
    with right.container(key="chart"):
        choice = st.selectbox(
            "Compare predictions for", sorted(sales.item.unique()), key="comparison"
        )
        sample = study.backtest.loc[
            (study.backtest.item == choice) & study.backtest.selected
        ]
        st.html(
            f'<div class="between">{ui.legend("Actual sales", "Prediction")}<span class="tag green">{sample.model.iloc[0]}</span></div>'
        )
        ui.evaluation_chart(sample)
    st.subheader("Selection by dish")
    st.dataframe(study.scores.round(3), hide_index=True, width="stretch")
    st.caption(
        "Each model sees past sales and known weekdays. Validation MAE selects the winner, with RMSE breaking ties. Test features use only earlier observations. Scores apply to one-day forecasts."
    )
    st.download_button(
        "Export test predictions",
        report_csv(study.backtest),
        "backtest.csv",
        "text/csv",
    )


def student(board):
    _, center, _ = st.columns([1, 2.5, 1])
    with center.container(key="student"):
        st.html(
            '<div class="screen-title">What should we serve?</div><div class="sub">Suggest a dish for the cafeteria menu.</div>'
        )
        st.caption(
            "Suggestions are visible to staff on this device. Leave out names, contact information and personal details."
        )
        with st.form("suggest", clear_on_submit=True):
            item = st.text_input(
                "Dish name", max_chars=60, placeholder="Roasted vegetable wrap"
            )
            note = st.text_area("Any serving ideas? (optional)", max_chars=200)
            if st.form_submit_button(
                "Send suggestion", type="primary", width="stretch"
            ):
                try:
                    board.submit(item, note)
                    st.success("Suggestion recorded for this week's review.")
                except ValueError as error:
                    st.error(str(error))


def suggestions(board):
    head, calendar = st.columns([2, 1])
    head.html('<div class="screen-title">Student suggestions</div>')
    day = calendar.date_input("Pick a day in the week", date.today())
    start = monday(day)
    rows = board.week(day)
    counts = summary(rows)
    st.caption(
        f"{start:%d %b %Y} – {start + timedelta(days=6):%d %b %Y} · "
        f"{len(rows)} {'request' if len(rows) == 1 else 'requests'} · "
        f"{len(counts)} distinct {'dish' if len(counts) == 1 else 'dishes'} · Local board shared across datasets"
    )
    if rows.empty:
        st.info("No suggestions this week. Switch to Student view to submit a dish.")
        return
    a, b = st.columns([1, 2])
    with a:
        st.subheader("Weekly counts")
        st.dataframe(counts, hide_index=True, width="stretch")
    with b:
        st.subheader("Review queue")
        st.dataframe(rows, hide_index=True, width="stretch")
        ids = rows.id.to_list()
        key = st.selectbox("Request ID", ids)
        record = rows[rows.id == key].iloc[0]
        st.text(f"{record['item']} · {record.note}" if record.note else record["item"])
        status = st.selectbox(
            "Status", STATES, index=STATES.index(record.status), key=f"state-{key}"
        )
        if st.button("Update status", type="primary"):
            board.update(key, status)
            st.session_state.updated = True
            st.rerun()
        if st.session_state.pop("updated", False):
            st.success("Review status saved.")


def main():
    st.set_page_config(
        page_title="EcoBite AI 2.0", page_icon=":material/eco:", layout="wide"
    )
    st.html(ROOT / "ecobite/style.css")
    brand, nav, role = st.columns([1, 2.2, 0.76], vertical_alignment="center")
    brand.html(
        '<div class="logo"><i class="fruit"></i>EcoBite AI<span class="version">2.0</span></div>'
    )
    view = role.selectbox(
        "Workspace",
        ["Staff view", "Student view"],
        label_visibility="collapsed",
        icon=":material/person:",
    )
    board = Board(HOME / "suggestions.sqlite3")
    if view == "Student view":
        st.html('<div class="rule"></div>')
        student(board)
        return
    page = nav.segmented_control(
        "Staff menu",
        ["Planner", "Sales & data", "Models", "Suggestions"],
        default="Planner",
        required=True,
        key="nav",
        label_visibility="collapsed",
        width="stretch",
    )
    st.html('<div class="rule"></div>')
    if page == "Suggestions":
        suggestions(board)
        return
    if "dataset" not in st.session_state:
        load_data(DEMO.read_bytes(), "Synthetic demo")
    sales, study, label = st.session_state.dataset
    if page == "Planner":
        planner(sales, study, label)
    elif page == "Sales & data":
        historical(sales, label)
    else:
        performance(sales, study, label)


if __name__ == "__main__":
    main()
