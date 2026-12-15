"""Warm, accessible dashboard components for kitchen staff."""

from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

AMBER = "#ee771a"
GREEN = "#238369"


def chart(fig, height=280):
    fig.update_layout(
        height=height,
        margin={"l": 45, "r": 18, "b": 38, "t": 16},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#7c6955", "family": "Arial", "size": 12},
        showlegend=False,
        hovermode="x unified",
        hoverlabel={"bgcolor": "#fff", "font_color": "#3b2d1d"},
    )
    fig.update_yaxes(
        gridcolor="#efe5d9",
        zeroline=False,
        rangemode="tozero",
        nticks=5,
        tickformat="~s",
    )
    fig.update_xaxes(showgrid=False, nticks=6)
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False})


def demand_chart(history, future):
    fig = go.Figure()
    recent = history.tail(21)
    fig.add_scatter(
        x=recent.date,
        y=recent.sold,
        name="Sold",
        mode="lines+markers",
        line={"color": AMBER, "width": 3},
        marker={"size": 6},
        fill="tozeroy",
        fillcolor="rgba(245,140,32,.10)",
        hovertemplate="%{y:,.0f} sold<extra></extra>",
    )
    fig.add_scatter(
        x=[recent.date.iloc[-1], *future.date],
        y=[recent.sold.iloc[-1], *future.forecast],
        name="Forecast",
        mode="lines+markers",
        line={"color": GREEN, "dash": "dash", "width": 3},
        marker={"size": 7},
        hovertemplate="%{y:,.1f} forecast<extra></extra>",
    )
    fig.add_vrect(
        x0=recent.date.iloc[-1] + pd.Timedelta(hours=12),
        x1=future.date.max() + pd.Timedelta(hours=8),
        fillcolor=GREEN,
        opacity=0.05,
        line_width=0,
        layer="below",
    )
    fig.update_xaxes(tickformat="%d %b")
    chart(fig, 272)


def sales_chart(group):
    fig = go.Figure()
    fig.add_scatter(
        x=group.date, y=group.sold, name="Sold", line={"color": GREEN, "width": 2}
    )
    if "prepared" in group:
        fig.add_scatter(
            x=group.date,
            y=group.prepared,
            name="Prepared",
            line={"color": AMBER, "width": 2},
        )
    fig.update_xaxes(tickformat="%d %b")
    chart(fig)


def evaluation_chart(sample):
    fig = go.Figure()
    fig.add_scatter(
        x=sample.date, y=sample.actual, name="Actual", line={"color": AMBER, "width": 3}
    )
    fig.add_scatter(
        x=sample.date,
        y=sample.prediction,
        name="Prediction",
        line={"color": GREEN, "width": 3, "dash": "dot"},
    )
    fig.update_xaxes(tickformat="%d %b")
    chart(fig)


def heading(title, source, last):
    st.html(
        f'<div class="screen-title">{title}</div><div class="source"><span class="tag">{source}</span>'
        f"<span>Sales through {last:%d %b %Y}</span></div>"
    )


def card(label, value, caption, mark, highlight=False):
    return f"""<div class="card {"orange" if highlight else ""}">
        <div class="card-head">{label}<span class="mark">{mark}</span></div>
        <div class="value">{value}</div><div class="small">{caption}</div></div>"""


def legend(warm, cool):
    return f'<div class="legend"><span><i style="background:{AMBER}"></i>{warm}</span><span><i style="background:{GREEN}"></i>{cool}</span></div>'


def quantities(daily):
    highest = max(daily.prepare.max(), 1)
    bars = []
    for row in daily.itertuples():
        bars.append(f"""<div class="dish"><div class="between"><span>{escape(row.item)}</span><b>{row.prepare:,}</b></div>
                 <div class="track"><div style="width:{row.prepare / highest:.2%}"></div></div></div>""")
    st.html("".join(bars))


def tips(messages):
    with st.container(key="tips"):
        st.html('<div class="title">Service notes</div>')
        for i, (col, note) in enumerate(zip(st.columns(len(messages)), messages), 1):
            col.html(f'<div class="tip"><b>{i}</b><span>{escape(note)}</span></div>')
