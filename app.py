"""app.py - Smart Student Affairs Workforce & Crowd Management Simulation System (BAS221).

Run with:  streamlit run app.py
"""
import json
import os
import sqlite3
import subprocess
import sys

# --- Launcher: makes the plain "Run" button / `python app.py` work from any Python. ---------------
# If the Python that started this file lacks the libraries, re-start it with the project's .venv.
_HERE = os.path.dirname(os.path.abspath(__file__))
if __name__ == "__main__":
    try:
        import importlib.util as _ilu
        _missing = any(_ilu.find_spec(m) is None for m in ("streamlit", "scipy", "numpy", "pandas", "plotly"))
    except Exception:
        _missing = True
    _venv_py = os.path.join(_HERE, ".venv", "Scripts", "python.exe")
    if _missing and os.path.exists(_venv_py) and \
            os.path.abspath(sys.executable).lower() != os.path.abspath(_venv_py).lower():
        sys.exit(subprocess.call([_venv_py, os.path.abspath(__file__)], cwd=_HERE))
    if _missing:
        print("Missing libraries. Run in this folder:  py -3.12 -m venv .venv  then  "
              ".venv\\Scripts\\python.exe -m pip install -r requirements.txt")
        sys.exit(1)

import numpy as np
import pandas as pd
import streamlit as st

try:
    from streamlit.runtime import exists as _st_runtime_exists
except Exception:  # pragma: no cover
    _st_runtime_exists = lambda: True

if not _st_runtime_exists():
    from streamlit.web import cli as _stcli

    os.chdir(_HERE)
    sys.argv = ["streamlit", "run", os.path.abspath(__file__)]
    sys.exit(_stcli.main())

import database as db
import simulation_engine as sim
import ui_components as ui

st.set_page_config(page_title="Student Affairs Workforce Simulation", page_icon="🎓", layout="wide",
                   initial_sidebar_state="expanded")
db.init_db()
ui.inject_css()

SIM_KEYS = ["total_students", "daily_requests", "hours_per_day", "mean_service", "std_service",
            "distribution", "current_staff", "peak_multiplier", "target_wait", "replications"]
DEFAULTS = {"id": 0, "name": "", "total_students": 5000, "daily_requests": 100, "hours_per_day": 7,
            "mean_service": 8.0, "std_service": 3.0, "distribution": "Poisson", "current_staff": 4,
            "peak_multiplier": 1.3, "target_wait": 15.0, "replications": 100}
RISK_ORDER = {"Low": 0, "Medium": 1, "High": 2}


def dept_key(d):
    return json.dumps({k: d[k] for k in SIM_KEYS}, sort_keys=True)


@st.cache_data(show_spinner=False)
def cached_analysis(key: str):
    return sim.analyze(json.loads(key))


@st.cache_data(show_spinner=False)
def cached_sensitivity(key: str):
    p = json.loads(key)
    a = cached_analysis(key)
    return sim.sensitivity(p, a["current_staff"], a["recommended_staff"])


def clamp_i(v, lo, hi):
    return int(min(max(int(v), lo), hi))


def clamp_f(v, lo, hi):
    return float(min(max(float(v), lo), hi))


# ----------------------------------------------------------------------------- login
def page_login():
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        ui.page_header("Student Affairs Workforce Simulation",
                       "Smart Workforce & Crowd Management · BAS221 Modeling & Simulation")
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in")
        if submitted:
            user = db.authenticate(username.strip(), password)
            if user:
                st.session_state["user"] = user
                st.rerun()
            else:
                ui.notice("Invalid username or password.", "error")


# ----------------------------------------------------------------------------- shared blocks
def result_block(d, a):
    c, r = a["current"], a["recommended"]
    lo, hi = c["wait_ci"]
    k = st.columns(4)
    with k[0]:
        ui.kpi_card("Current Staff", a["current_staff"], "configured headcount", ui.NAVY)
    with k[1]:
        ui.kpi_card("Recommended Staff", a["recommended_staff"],
                    f"gap {a['gap']:+d} (positive = shortage)", ui.TEAL)
    with k[2]:
        ui.kpi_card("Avg Wait (current)", f"{c['wait_mean']:.1f} min", f"95% CI [{lo:.1f}, {hi:.1f}]", ui.AMBER)
    with k[3]:
        ui.kpi_card("Congestion Risk", a["risk"], f"utilization {c['util_mean'] * 100:.0f}%",
                    ui.RISK_COLORS[a["risk"]])
    g1, g2 = st.columns(2)
    with g1:
        ui.show_chart(ui.distribution_fig(c, d["target_wait"], f"Wait distribution - current ({a['current_staff']} staff)"))
    with g2:
        ui.show_chart(ui.distribution_fig(r, d["target_wait"], f"Wait distribution - recommended ({a['recommended_staff']} staff)"))
    labels = sim.hour_labels(len(c["hourly_queue"]))
    ui.show_chart(ui.hourly_fig(labels, c["hourly_queue"], r["hourly_queue"], c["hourly_arrivals"]))
    st.markdown("**Operational recommendations**")
    for tip in a["recommendations"]:
        st.markdown(f"- {tip}")


def load_items():
    depts = db.get_departments()
    with st.spinner("Running Monte Carlo simulations..."):
        return [(d, cached_analysis(dept_key(d))) for d in depts]


# ----------------------------------------------------------------------------- dashboard
def page_dashboard():
    ui.page_header("Executive Dashboard", "Workforce adequacy and congestion overview across all departments")
    items = load_items()
    if not items:
        st.info("No departments yet. An admin can add one in the Simulation Studio.")
        return
    total_students = sum(d["total_students"] for d, _ in items)
    cur_staff = sum(a["current_staff"] for _, a in items)
    rec_staff = sum(a["recommended_staff"] for _, a in items)
    gap = rec_staff - cur_staff
    weights = [d["daily_requests"] * d["peak_multiplier"] for d, _ in items]
    avg_wait = sum(w * a["current"]["wait_mean"] for w, (_, a) in zip(weights, items)) / max(sum(weights), 1e-9)
    overall = max((a["risk"] for _, a in items), key=RISK_ORDER.get)
    n_high = sum(1 for _, a in items if a["risk"] == "High")

    k = st.columns(6)
    with k[0]:
        ui.kpi_card("Total Students", f"{total_students:,}", "sum of department populations", ui.NAVY)
    with k[1]:
        ui.kpi_card("Current Staff", cur_staff, f"{len(items)} departments", ui.NAVY)
    with k[2]:
        ui.kpi_card("Recommended Staff", rec_staff, "simulation-based optimum", ui.TEAL)
    with k[3]:
        ui.kpi_card("Staffing Gap", f"{gap:+d}", "shortage" if gap > 0 else ("surplus" if gap < 0 else "balanced"),
                    ui.CORAL if gap > 0 else (ui.EMERALD if gap <= 0 else ui.AMBER))
    with k[4]:
        ui.kpi_card("Congestion Risk", overall, f"{n_high} department(s) high", ui.RISK_COLORS[overall])
    with k[5]:
        ui.kpi_card("Avg Wait Time", f"{avg_wait:.1f} min", "demand-weighted, current staff", ui.AMBER)

    df = pd.DataFrame({"Department": [d["name"] for d, _ in items],
                       "Current": [a["current_staff"] for _, a in items],
                       "Recommended": [a["recommended_staff"] for _, a in items]})
    hmax = max(len(a["current"]["hourly_queue"]) for _, a in items)

    def agg(key, which):
        return sum(np.pad(a[which][key], (0, hmax - len(a[which][key]))) for _, a in items)

    c1, c2 = st.columns(2)
    with c1:
        ui.show_chart(ui.staff_bar(df))
    with c2:
        ui.show_chart(ui.hourly_fig(sim.hour_labels(hmax), agg("hourly_queue", "current"),
                                    agg("hourly_queue", "recommended"), agg("hourly_arrivals", "current")))

    st.markdown("### Department deep-dive")
    names = [d["name"] for d, _ in items]
    sel = st.selectbox("Department", names, key="dash_dept")
    d, a = next((d, a) for d, a in items if d["name"] == sel)
    t1, t2, t3 = st.tabs(["Distribution & Confidence Interval", "Sensitivity Analysis", "What-If Lab"])
    with t1:
        g1, g2 = st.columns(2)
        with g1:
            ui.show_chart(ui.distribution_fig(a["current"], d["target_wait"], f"Current ({a['current_staff']} staff)"))
        with g2:
            ui.show_chart(ui.distribution_fig(a["recommended"], d["target_wait"],
                                              f"Recommended ({a['recommended_staff']} staff)"))
        c = a["current"]
        st.caption(f"Mean = {c['wait_mean']:.2f} min, Std Dev = {c['wait_std']:.2f} min, "
                   f"95% CI = [{c['wait_ci'][0]:.2f}, {c['wait_ci'][1]:.2f}] over {c['reps']} simulated days.")
    with t2:
        with st.spinner("Computing sensitivity grid..."):
            sdf = cached_sensitivity(dept_key(d))
        line, heat = ui.sensitivity_figs(sdf, d["target_wait"])
        g1, g2 = st.columns(2)
        with g1:
            ui.show_chart(line)
        with g2:
            ui.show_chart(heat)
    with t3:
        w1, w2 = st.columns(2)
        mult = w1.slider("Peak multiplier (registration / exam season)", 0.5, 3.0,
                         clamp_f(d["peak_multiplier"], 0.5, 3.0), 0.05, key=f"wi_m_{sel}")
        staff = w2.slider("Staff headcount", 1, 40, clamp_i(d["current_staff"], 1, 40), 1, key=f"wi_s_{sel}")
        r = sim.replicate(dict(d, peak_multiplier=float(mult)), staff, min(int(d["replications"]), 60))
        risk = sim.risk_level(r, d["target_wait"])
        m = st.columns(4)
        with m[0]:
            ui.kpi_card("Avg Wait", f"{r['wait_mean']:.1f} min", f"95% CI [{r['wait_ci'][0]:.1f}, {r['wait_ci'][1]:.1f}]", ui.AMBER)
        with m[1]:
            ui.kpi_card("Utilization", f"{r['util_mean'] * 100:.0f}%", "server busy share", ui.NAVY)
        with m[2]:
            ui.kpi_card("Avg Queue Length", f"{r['queue_mean']:.1f}", f"peak ~{r['queue_max']:.0f}", ui.TEAL)
        with m[3]:
            ui.kpi_card("Risk", risk, f"target {d['target_wait']:.0f} min", ui.RISK_COLORS[risk])


# ----------------------------------------------------------------------------- studio
def page_studio():
    ui.page_header("Data Input & Simulation Studio",
                   "Add or edit a department, save it to SQLite and run the simulation immediately")
    depts = db.get_departments()
    opts = {0: "➕ New department"}
    opts.update({d["id"]: d["name"] for d in depts})
    sel = st.selectbox("Select a department to edit, or create a new one", list(opts.keys()),
                       format_func=lambda k: opts[k])
    cur = next((d for d in depts if d["id"] == sel), DEFAULTS)
    with st.form(f"dept_form_{sel}"):
        name = st.text_input("Department name", value=cur["name"], key=f"name_{sel}")
        a1, a2, a3 = st.columns(3)
        total = a1.slider("Total students", 0, 50000, clamp_i(cur["total_students"], 0, 50000), 100, key=f"ts_{sel}")
        reqs = a2.slider("Daily requests", 1, 2000, clamp_i(cur["daily_requests"], 1, 2000), 5, key=f"dr_{sel}")
        hours = a3.slider("Operating hours / day", 1, 12, clamp_i(cur["hours_per_day"], 1, 12), 1, key=f"hp_{sel}")
        b1, b2, b3 = st.columns(3)
        mean_s = b1.slider("Mean service time (min)", 0.5, 60.0, clamp_f(cur["mean_service"], 0.5, 60.0), 0.5,
                           key=f"ms_{sel}")
        std_s = b2.slider("Service std dev (min)", 0.0, 30.0, clamp_f(cur["std_service"], 0.0, 30.0), 0.5,
                          key=f"ss_{sel}")
        dist = b3.selectbox("Arrival / service distribution", sim.DISTRIBUTIONS,
                            index=sim.DISTRIBUTIONS.index(cur["distribution"]) if cur["distribution"] in sim.DISTRIBUTIONS else 0,
                            key=f"di_{sel}")
        c1, c2, c3, c4 = st.columns(4)
        staff = c1.slider("Current staff count", 1, 50, clamp_i(cur["current_staff"], 1, 50), 1, key=f"cs_{sel}")
        peak = c2.slider("Peak season multiplier", 0.5, 3.0, clamp_f(cur["peak_multiplier"], 0.5, 3.0), 0.05,
                         key=f"pm_{sel}")
        target = c3.slider("Target max wait (min)", 1.0, 120.0, clamp_f(cur["target_wait"], 1.0, 120.0), 1.0,
                           key=f"tw_{sel}")
        reps = c4.slider("Simulation replications (days)", 5, 300, clamp_i(cur["replications"], 5, 300), 5,
                         key=f"rp_{sel}")
        submitted = st.form_submit_button("💾 Save & Run Simulation")

    if submitted:
        if not name.strip():
            ui.notice("Please enter a department name.", "error")
        else:
            d = {"id": sel or None, "name": name.strip(), "total_students": total, "daily_requests": reqs,
                 "hours_per_day": hours, "mean_service": mean_s, "std_service": std_s, "distribution": dist,
                 "current_staff": staff, "peak_multiplier": peak, "target_wait": target, "replications": reps}
            try:
                dept_id = db.upsert_department(d)
            except sqlite3.IntegrityError:
                ui.notice("A department with this name already exists. Choose a different name.", "error")
            else:
                d["id"] = dept_id
                d = {**d, **{k: (float(d[k]) if k in ("mean_service", "std_service", "peak_multiplier", "target_wait")
                                 else (int(d[k]) if k not in ("distribution",) else d[k])) for k in SIM_KEYS}}
                with st.spinner("Running simulation..."):
                    an = cached_analysis(dept_key(d))
                db.save_run(dept_id, d["name"], an)
                ui.notice(f"Saved '{d['name']}' and ran {an['current']['reps']} simulated days.", "success")
                result_block(d, an)

    if sel:
        with st.expander("Danger zone"):
            ok = st.checkbox(f"Confirm deleting '{opts[sel]}'", key=f"del_ok_{sel}")
            if st.button("Delete department", key=f"del_btn_{sel}") and ok:
                db.delete_department(sel)
                st.toast("Department deleted")
                st.rerun()

    st.markdown("### Simulation run history")
    runs = db.get_runs(50)
    if runs.empty:
        st.caption("No simulation runs saved yet.")
    else:
        ui.show_table(runs.drop(columns=["id", "department_id"]))


# ----------------------------------------------------------------------------- results
def risk_style(v):
    return {"High": "background-color:#FEE2E2;color:#991B1B;font-weight:600",
            "Medium": "background-color:#FEF3C7;color:#92400E;font-weight:600",
            "Low": "background-color:#D1FAE5;color:#065F46;font-weight:600"}.get(v, "")


def page_results():
    ui.page_header("Results, Statistical Analysis & Reports",
                   "Current vs. recommended staffing with 95% confidence intervals")
    items = load_items()
    if not items:
        st.info("No departments to analyze yet.")
        return
    rows = []
    for d, a in items:
        c, r = a["current"], a["recommended"]
        rows.append({
            "Department": d["name"], "Students": d["total_students"], "Current Staff": a["current_staff"],
            "Recommended Staff": a["recommended_staff"], "Gap": a["gap"],
            "Utilization (Current %)": round(c["util_mean"] * 100, 1),
            "Expected Queue Length": round(c["queue_mean"], 2),
            "Expected Wait (min)": round(c["wait_mean"], 2),
            "Wait Std Dev (min)": round(c["wait_std"], 2),
            "95% CI Wait (min)": f"[{c['wait_ci'][0]:.2f}, {c['wait_ci'][1]:.2f}]",
            "Target Wait (min)": d["target_wait"],
            "Wait @ Recommended (min)": round(r["wait_mean"], 2),
            "Utilization (Recommended %)": round(r["util_mean"] * 100, 1),
            "Risk": a["risk"], "Recommendation": " ".join(a["recommendations"][:2])})
    df = pd.DataFrame(rows)
    styler = df.style
    apply_map = getattr(styler, "map", None) or styler.applymap
    styler = apply_map(risk_style, subset=["Risk"])
    ui.show_table(styler)
    st.caption("Gap = Recommended - Current (positive = shortage, negative = surplus). "
               "Results are averages over the simulated days of each department.")
    st.download_button("⬇️ Download CSV report", data=df.to_csv(index=False).encode("utf-8-sig"),
                       file_name="student_affairs_staffing_report.csv", mime="text/csv")

    st.markdown("### Recommendations by department")
    for d, a in items:
        with st.expander(f"{d['name']} - {a['risk']} risk"):
            for tip in a["recommendations"]:
                st.markdown(f"- {tip}")

    with st.expander("System model specification (course concepts)"):
        st.table(pd.DataFrame({
            "Concept": ["Entities", "Attributes", "Activities", "Events", "State variables",
                        "Distributions", "Statistics", "Monte Carlo", "What-if analysis"],
            "In this system": [
                "Student service requests",
                "Department / service type, arrival time, service time, peak factor",
                "Service (random duration)",
                "Arrival, service start, departure",
                "Busy staff count, queue length, server utilization",
                "Poisson / Normal / Uniform (numpy.random), Exponential service for Poisson",
                "Mean, standard deviation, 95% confidence interval (scipy.stats Student t)",
                "Multi-day replications per department to avoid small-sample bias",
                "Peak multiplier and staff headcount sensitivity grid + live What-If Lab"]}))

    with st.expander("Simulation run history"):
        runs = db.get_runs(100)
        if runs.empty:
            st.caption("No runs saved yet. Run a simulation from the Studio.")
        else:
            ui.show_table(runs.drop(columns=["id", "department_id"]))


# ----------------------------------------------------------------------------- main
def main():
    if "user" not in st.session_state:
        page_login()
        return
    user = st.session_state["user"]
    pages = ["Executive Dashboard", "Results & Reports"]
    if user["role"] == "Admin":
        pages.insert(1, "Simulation Studio")
    with st.sidebar:
        st.markdown("## 🎓 Student Affairs\n**Workforce Simulation**")
        st.markdown(f"Signed in as **{user['username']}** ({user['role']})")
        page = st.radio("Navigation", pages, label_visibility="collapsed")
        if st.button("Log out"):
            st.session_state.pop("user", None)
            st.rerun()
    if page == "Executive Dashboard":
        page_dashboard()
    elif page == "Simulation Studio":
        page_studio()
    else:
        page_results()


main()
