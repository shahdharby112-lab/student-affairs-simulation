"""simulation_engine.py - discrete-event, multi-server queue simulation with Monte Carlo replications.

System model (BAS221):
  Entities        : student service requests
  Attributes      : department / service type, arrival time, service time, peak factor
  Activities      : service (random duration: Exponential / Normal / Uniform)
  Events          : arrival, service start, departure
  State variables : busy staff count, queue length, server utilization

Arrival distribution option -> arrival counts per hour and service-time law:
  Poisson : Poisson hourly counts (exponential inter-arrivals), Exponential service (M/M/c style)
  Normal  : Normal hourly counts (sd = 25% of mean), Normal service time (truncated at 0.25 min)
  Uniform : Uniform hourly counts (+/-30%), Uniform service time with the given mean and std
"""
import heapq
import math

import numpy as np
import pandas as pd
from scipy import stats

OPEN_HOUR = 8          # counters open at 08:00 (labels only)
UTIL_CAP = 0.90        # utilization ceiling used when recommending staff
SEED = 2026            # fixed seed -> reproducible results (common random numbers)
DISTRIBUTIONS = ["Poisson", "Normal", "Uniform"]


def hour_labels(hours: int):
    return [f"{OPEN_HOUR + i:02d}:00" for i in range(int(hours))]


def hour_weights(hours: int) -> np.ndarray:
    """Share of the daily demand per operating hour (mid-morning peak)."""
    x = np.arange(hours)
    w = 0.6 + 0.8 * np.exp(-((x - 0.35 * (hours - 1)) ** 2) / (2 * (0.25 * hours + 0.5) ** 2))
    return w / w.sum()


def service_times(rng, p, n):
    mean = max(float(p["mean_service"]), 0.1)
    std = max(float(p["std_service"]), 0.0)
    dist = p["distribution"]
    if dist == "Normal":
        x = rng.normal(mean, std, n)
    elif dist == "Uniform":
        half = math.sqrt(3.0) * std
        x = rng.uniform(max(mean - half, 0.0), mean + half, n)
    else:
        x = rng.exponential(mean, n)
    return np.maximum(x, 0.25)


def ci95(x):
    """95% confidence interval of the mean (Student t)."""
    x = np.asarray(x, dtype=float)
    m = float(x.mean())
    if len(x) < 2:
        return (m, m)
    sem = float(stats.sem(x))
    if not np.isfinite(sem) or sem == 0:
        return (m, m)
    lo, hi = stats.t.interval(0.95, len(x) - 1, loc=m, scale=sem)
    return (float(max(lo, 0.0)), float(hi))


def _day(rng, p, staff):
    """Simulate one operating day with `staff` identical servers (FIFO)."""
    hours = int(p["hours_per_day"])
    total = hours * 60
    lam = float(p["daily_requests"]) * float(p["peak_multiplier"]) * hour_weights(hours)
    dist = p["distribution"]
    if dist == "Normal":
        counts = np.maximum(0, np.rint(rng.normal(lam, 0.25 * lam))).astype(int)
    elif dist == "Uniform":
        counts = np.rint(rng.uniform(0.7 * lam, 1.3 * lam)).astype(int)
    else:
        counts = rng.poisson(lam)
    n = int(counts.sum())
    if n == 0:
        z = np.zeros(hours)
        return {"wait": 0.0, "queue": 0.0, "qmax": 0.0, "util": 0.0, "hq": z,
                "arrivals": counts.astype(float), "n": 0}
    arr = np.sort(np.concatenate([h * 60.0 + rng.uniform(0, 60, int(c)) for h, c in enumerate(counts)]))
    svc = service_times(rng, p, n)
    free = [0.0] * int(staff)                 # heap of server-available times
    start = np.empty(n)
    a_list, s_list = arr.tolist(), svc.tolist()
    for i in range(n):                        # events: arrival -> service start -> departure
        f = free[0]
        s = a_list[i] if a_list[i] > f else f
        start[i] = s
        heapq.heapreplace(free, s + s_list[i])
    end = np.sort(start + svc)
    t = np.arange(total, dtype=float) + 0.5   # 1-minute state-variable grid
    started = np.searchsorted(start, t, side="right")
    queue = np.searchsorted(arr, t, side="right") - started          # queue length
    busy = started - np.searchsorted(end, t, side="right")           # busy staff count
    return {"wait": float((start - arr).mean()), "queue": float(queue.mean()),
            "qmax": float(queue.max()), "util": float(busy.mean() / staff),
            "hq": queue.reshape(hours, 60).mean(axis=1), "arrivals": counts.astype(float), "n": n}


def replicate(p, staff, reps=None, seed=SEED):
    """Monte Carlo: run `reps` independent days and summarize (mean, std, 95% CI)."""
    reps = max(1, int(reps if reps else p["replications"]))
    staff = max(1, int(staff))
    rng = np.random.default_rng(seed)
    days = [_day(rng, p, staff) for _ in range(reps)]
    w = np.array([d["wait"] for d in days])
    u = np.array([d["util"] for d in days])
    q = np.array([d["queue"] for d in days])
    return {
        "staff": staff, "reps": reps, "wait_samples": w,
        "wait_mean": float(w.mean()), "wait_std": float(w.std(ddof=1)) if reps > 1 else 0.0,
        "wait_ci": ci95(w), "util_mean": float(u.mean()), "util_ci": ci95(u),
        "queue_mean": float(q.mean()), "queue_ci": ci95(q),
        "queue_max": float(np.mean([d["qmax"] for d in days])),
        "hourly_queue": np.mean([d["hq"] for d in days], axis=0),
        "hourly_arrivals": np.mean([d["arrivals"] for d in days], axis=0),
        "requests_mean": float(np.mean([d["n"] for d in days])),
    }


def recommend_staff(p) -> int:
    """Smallest headcount meeting the target wait (with 10% margin) and utilization cap."""
    hours = int(p["hours_per_day"])
    load = float(p["daily_requests"]) * float(p["peak_multiplier"]) * float(p["mean_service"]) / (hours * 60.0)
    first = max(1, math.ceil(load / UTIL_CAP))
    reps = max(10, min(int(p["replications"]), 40))
    for c in range(first, first + 60):
        r = replicate(p, c, reps)
        if r["wait_mean"] <= 0.9 * float(p["target_wait"]) and r["util_mean"] <= UTIL_CAP + 0.02:
            return c
    return first + 59


def risk_level(res, target) -> str:
    if res["wait_mean"] > target or res["util_mean"] > 0.92:
        return "High"
    if res["wait_mean"] > 0.5 * target or res["util_mean"] > 0.80:
        return "Medium"
    return "Low"


def recommendations(p, cur, rec, risk):
    gap = rec["staff"] - cur["staff"]
    tips = []
    if gap > 0:
        tips.append(f"Add {gap} staff member(s)/counter(s) (from {cur['staff']} to {rec['staff']}) to keep the "
                    f"average wait under {p['target_wait']:.0f} min at a {p['peak_multiplier']:.2f}x peak factor.")
    elif gap < 0:
        tips.append(f"Staffing exceeds the need by {-gap}: reallocate {-gap} staff member(s) to busier "
                    f"departments or back-office work.")
    else:
        tips.append("Current staffing already matches the recommended level.")
    labels = hour_labels(int(p["hours_per_day"]))
    pk = int(np.argmax(cur["hourly_arrivals"]))
    tips.append(f"Demand peaks around {labels[pk]}: schedule full staffing then and shift breaks outside that hour.")
    if risk == "High":
        tips.append("Congestion risk is HIGH: open extra counters at peak hours and offer pre-booked or online "
                    "appointments to flatten arrivals.")
    elif risk == "Medium":
        tips.append("Congestion risk is MEDIUM: keep a flexible 'float' employee for peak hours and monitor queues.")
    else:
        tips.append("Congestion risk is LOW: keep current operations and re-check before registration/exam periods.")
    return tips


def analyze(p_in) -> dict:
    """Full analysis of one department: current vs. recommended staffing."""
    p = dict(p_in)
    if p.get("distribution") not in DISTRIBUTIONS:
        p["distribution"] = "Poisson"
    cur = replicate(p, p["current_staff"])
    rec_staff = recommend_staff(p)
    rec = cur if rec_staff == cur["staff"] else replicate(p, rec_staff)
    risk = risk_level(cur, float(p["target_wait"]))
    return {"params": p, "current": cur, "recommended": rec, "current_staff": cur["staff"],
            "recommended_staff": rec["staff"], "gap": rec["staff"] - cur["staff"], "risk": risk,
            "risk_recommended": risk_level(rec, float(p["target_wait"])),
            "recommendations": recommendations(p, cur, rec, risk)}


def sensitivity(p, cur_staff, rec_staff, multipliers=(1.0, 1.25, 1.5, 1.75, 2.0), reps=30) -> pd.DataFrame:
    """What-if grid: average wait for staff headcounts x peak multipliers."""
    staffs = sorted({max(1, cur_staff - 2), cur_staff, cur_staff + 1, max(1, rec_staff - 1),
                     rec_staff, rec_staff + 1, rec_staff + 2})
    rows = []
    for m in multipliers:
        q = dict(p, peak_multiplier=float(m))
        for c in staffs:
            r = replicate(q, c, reps)
            rows.append({"Peak Multiplier": float(m), "Staff": int(c),
                         "Avg Wait (min)": r["wait_mean"], "Utilization": r["util_mean"]})
    return pd.DataFrame(rows)
