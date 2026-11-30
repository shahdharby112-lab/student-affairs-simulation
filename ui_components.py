"""ui_components.py - Python-injected CSS theme, KPI cards and Plotly chart builders."""
import html

import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
from scipy import stats

NAVY, TEAL, AMBER, CORAL, EMERALD = "#0F294A", "#0D9488", "#D97706", "#DC2626", "#059669"
BG, CARD, BORDER = "#F4F7FB", "#FFFFFF", "#E2E8F0"
RISK_COLORS = {"Low": EMERALD, "Medium": AMBER, "High": CORAL}
PALETTE = [NAVY, TEAL, AMBER, CORAL, EMERALD, "#6366F1", "#64748B"]

CSS = """
<style>
.stApp {background:#F4F7FB;}
header[data-testid="stHeader"] {background:transparent;}
.block-container {padding-top:1.5rem; max-width:1400px;}
[data-testid="stAppViewContainer"] h1, [data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3, [data-testid="stAppViewContainer"] h4 {color:#0F294A;}
[data-testid="stAppViewContainer"] p, [data-testid="stAppViewContainer"] li,
[data-testid="stAppViewContainer"] label {color:#1E293B;}
[data-testid="stSidebar"] {background:#0F294A;}
[data-testid="stSidebar"] * {color:#F1F5F9 !important;}
[data-testid="stSidebar"] .stButton > button {background:#0D9488; border:none; border-radius:8px;}
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
    background:#0D9488 !important; color:#FFFFFF !important; border:none !important;
    border-radius:8px; font-weight:600;}
.stButton > button *, .stFormSubmitButton > button *, .stDownloadButton > button * {color:#FFFFFF !important;}
.stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover {
    background:#0F294A !important;}
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="select"] > div {
    background:#FFFFFF !important; border-color:#E2E8F0 !important;}
[data-baseweb="input"] input, [data-baseweb="base-input"] input, [data-baseweb="select"] * {
    color:#0F294A !important; -webkit-text-fill-color:#0F294A !important;}
[data-testid="stNumberInput"] button {background:#E2E8F0 !important;}
[data-testid="stNumberInput"] button * {color:#0F294A !important;}
[data-baseweb="popover"], [data-baseweb="popover"] ul, [data-baseweb="menu"] {background:#FFFFFF !important;}
[data-baseweb="popover"] li, [data-baseweb="popover"] li * {color:#0F294A !important;}
[data-testid="stSlider"] label, [data-testid="stSlider"] [data-testid="stTickBarMin"],
[data-testid="stSlider"] [data-testid="stTickBarMax"], [data-testid="stSlider"] [data-testid="stSliderThumbValue"] {
    color:#0F294A !important;}
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] {
    background:#0D9488 !important; border-radius:8px !important;}
[data-testid="stExpandSidebarButton"] *, [data-testid="stSidebarCollapsedControl"] *,
[data-testid="collapsedControl"] * {color:#FFFFFF !important; fill:#FFFFFF !important;}
.hero {background:linear-gradient(135deg,#0F294A 0%,#0D9488 100%); padding:22px 28px;
       border-radius:14px; margin-bottom:18px;}
.hero h1 {color:#FFFFFF !important; margin:0; font-size:1.7rem;}
.hero p {color:#CBD5E1 !important; margin:4px 0 0 0;}
.kpi {background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px; padding:14px 16px;
      box-shadow:0 1px 3px rgba(15,41,74,0.06); margin-bottom:10px;}
.kpi-l {font-size:0.78rem; color:#64748B !important; text-transform:uppercase; letter-spacing:0.04em;}
.kpi-v {font-size:1.8rem; font-weight:700; line-height:1.25;}
.kpi-s {font-size:0.78rem; color:#64748B !important;}
.demo {background:#FFFFFF; border:1px dashed #0D9488; border-radius:12px; padding:12px 16px; margin-top:12px;
       color:#0F294A !important;}
.demo * {color:#0F294A !important;}
div[data-testid="stForm"] {background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px;}
div[data-testid="stExpander"] {background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px;}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(title, subtitle=""):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


def kpi_card(label, value, sub="", color=TEAL):
    st.markdown(f'<div class="kpi" style="border-top:4px solid {color}"><div class="kpi-l">{label}</div>'
                f'<div class="kpi-v" style="color:{color} !important">{value}</div>'
                f'<div class="kpi-s">{sub}</div></div>', unsafe_allow_html=True)


def notice(text, kind="success"):
    """Always-readable message box (green = success, red = error, blue = info)."""
    colors = {"success": ("#D1FAE5", "#065F46", EMERALD), "error": ("#FEE2E2", "#991B1B", CORAL),
              "info": ("#E0F2FE", "#075985", TEAL)}
    bg, fg, border = colors.get(kind, colors["info"])
    st.markdown(f'<div style="background:{bg}; color:{fg}; border-left:6px solid {border}; padding:12px 16px; '
                f'border-radius:8px; font-weight:600; margin:8px 0;">{html.escape(str(text))}</div>',
                unsafe_allow_html=True)


def show_chart(fig):
    try:
        st.plotly_chart(fig, width="stretch")
    except TypeError:
        st.plotly_chart(fig, use_container_width=True)


def show_table(obj):
    try:
        st.dataframe(obj, width="stretch", hide_index=True)
    except TypeError:
        st.dataframe(obj, use_container_width=True, hide_index=True)


def _style(fig, title, height=380):
    fig.update_layout(template="plotly_white", title=dict(text=title, font=dict(color=NAVY, size=16)),
                      height=height, margin=dict(l=20, r=20, t=60, b=20), plot_bgcolor=CARD,
                      paper_bgcolor=CARD, font=dict(color="#1E293B"),
                      legend=dict(orientation="h", y=-0.2))
    return fig


def staff_bar(df):
    fig = go.Figure()
    fig.add_bar(x=df["Department"], y=df["Current"], name="Current staff", marker_color=NAVY, text=df["Current"])
    fig.add_bar(x=df["Department"], y=df["Recommended"], name="Recommended staff", marker_color=TEAL,
                text=df["Recommended"])
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Staff members")
    return _style(fig, "Current vs. Recommended Staff by Department")


def hourly_fig(labels, cur_q, rec_q, arrivals):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=labels, y=arrivals, name="Arrivals / hour", marker_color="#CBD5E1", secondary_y=False)
    fig.add_scatter(x=labels, y=cur_q, name="Queue - current staff", mode="lines+markers",
                    line=dict(color=CORAL, width=3), secondary_y=True)
    fig.add_scatter(x=labels, y=rec_q, name="Queue - recommended staff", mode="lines+markers",
                    line=dict(color=EMERALD, width=3), secondary_y=True)
    fig.update_yaxes(title_text="Arrivals", secondary_y=False)
    fig.update_yaxes(title_text="Avg queue length", secondary_y=True)
    return _style(fig, "Hourly Arrival & Queue Congestion Profile")


def distribution_fig(res, target, title):
    x = np.asarray(res["wait_samples"], dtype=float)
    mean = res["wait_mean"]
    lo, hi = res["wait_ci"]
    fig = go.Figure()
    fig.add_histogram(x=x, histnorm="probability density", marker_color=TEAL, opacity=0.75,
                      name="Daily avg. wait")
    sd = float(x.std(ddof=1)) if len(x) > 1 else 0.0
    if sd > 0:
        xs = np.linspace(max(0.0, x.min() - sd), x.max() + sd, 200)
        fig.add_scatter(x=xs, y=stats.norm.pdf(xs, mean, sd), mode="lines", name="Normal fit",
                        line=dict(color=NAVY, width=2))
    fig.add_vrect(x0=lo, x1=hi, fillcolor=AMBER, opacity=0.3, line_width=0)
    fig.add_vline(x=mean, line_color=NAVY, line_dash="dash", annotation_text=f"mean {mean:.1f}")
    fig.add_vline(x=target, line_color=CORAL, line_dash="dot", annotation_text="target")
    fig.update_xaxes(title_text="Average wait per day (min)  |  shaded = 95% CI of the mean")
    fig.update_yaxes(title_text="Density")
    return _style(fig, title)


def sensitivity_figs(df, target):
    line = px.line(df, x="Peak Multiplier", y="Avg Wait (min)", color=df["Staff"].astype(str), markers=True,
                   color_discrete_sequence=PALETTE, labels={"color": "Staff"})
    line.add_hline(y=target, line_dash="dot", line_color=CORAL, annotation_text="target wait")
    _style(line, "Sensitivity: Wait vs. Peak Multiplier (by staff level)")
    piv = df.pivot_table(index="Staff", columns="Peak Multiplier", values="Avg Wait (min)")
    heat = go.Figure(go.Heatmap(
        z=piv.values, x=[f"{c:.2f}x" for c in piv.columns], y=[f"{int(i)} staff" for i in piv.index],
        colorscale=[[0, EMERALD], [0.5, AMBER], [1, CORAL]], zmin=0, zmax=max(2 * target, 1.0),
        text=np.round(piv.values, 1), texttemplate="%{text}", colorbar=dict(title="min")))
    heat.update_yaxes(type="category")
    _style(heat, "What-If Heatmap: Avg Wait (min)")
    return line, heat
