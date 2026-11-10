"""Look and feel of the dashboard: Plotly chart template, CSS loading and small HTML building blocks.

Only presentation lives here. Every number shown is computed in app.py and passed in as text.
"""
from html import escape
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

CSS_FILE = Path(__file__).with_name("styles.css")
FONT = "Inter, -apple-system, Segoe UI, sans-serif"
TEXT = "#cbd5e1"
GRID = "rgba(148, 163, 184, 0.12)"
AXIS_LINE = "rgba(148, 163, 184, 0.28)"

# One template for every chart, layered on plotly_dark so anything not set here still suits a dark page
pio.templates["kenyir"] = go.layout.Template(layout=dict(
    font=dict(family=FONT, color=TEXT, size=13),
    title=dict(font=dict(size=15, color="#f1f5f9"), x=0, xanchor="left"),
    paper_bgcolor="rgba(0,0,0,0)",   # transparent, so the card behind the chart shows through
    plot_bgcolor="rgba(0,0,0,0)",
    colorway=["#38bdf8", "#f59e0b", "#34d399", "#a78bfa", "#f472b6"],
    xaxis=dict(gridcolor=GRID, linecolor=AXIS_LINE, zeroline=False, ticks="outside", tickcolor=AXIS_LINE),
    yaxis=dict(gridcolor=GRID, linecolor=AXIS_LINE, zeroline=False),
    legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=12)),
    hoverlabel=dict(bgcolor="#0f1a2b", bordercolor="#2a3b57", font=dict(family=FONT, color="#e2e8f0", size=12)),
))
pio.templates.default = "plotly_dark+kenyir"


def inject_css():
    st.markdown(f"<style>{CSS_FILE.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _html(markup):
    # One line with no indentation, so Markdown never mistakes the HTML for a code block
    st.markdown(" ".join(line.strip() for line in markup.splitlines()), unsafe_allow_html=True)


def hero(icon, title, subtitle):
    _html(f"""<div class="hero"><div class="hero-icon">{icon}</div>
              <div><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div></div>""")


def notice(label, text):
    _html(f'<div class="notice"><span>⚠️</span><div><b>{escape(label)}</b> {escape(text)}</div></div>')


def kpi_row(cards):
    """Row of KPI cards. Each card is (icon, label, value) or (icon, label, value, sub-line)."""
    parts = []
    for icon, label, value, *sub in cards:
        sub_line = f'<div class="kpi-delta">{escape(sub[0])}</div>' if sub and sub[0] else ""
        parts.append(f'<div class="kpi"><div class="kpi-icon">{icon}</div><div class="kpi-body">'
                     f'<div class="kpi-label">{escape(label)}</div><div class="kpi-value">{escape(value)}</div>'
                     f'{sub_line}</div></div>')
    _html(f'<div class="kpi-row">{"".join(parts)}</div>')


def sidebar_brand(icon, title, subtitle):
    _html(f"""<div class="brand"><div class="brand-icon">{icon}</div>
              <div><div class="brand-title">{escape(title)}</div><div class="brand-sub">{escape(subtitle)}</div></div>
              </div>""")


def side_label(text):
    _html(f'<div class="side-label">{escape(text)}</div>')


def side_card(*paragraphs):
    """Small sidebar card; paragraphs are trusted HTML written in app.py (used for <b> only)."""
    _html('<div class="side-card">' + "".join(f"<p>{p}</p>" for p in paragraphs) + "</div>")
