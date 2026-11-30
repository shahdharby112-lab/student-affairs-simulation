"""database.py - SQLite layer: auto schema creation, seeding, users, departments, run history."""
import hashlib
import hmac
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import pandas as pd

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "student_affairs_sim.db")
SALT = "bas221-student-affairs-v1"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS departments(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    total_students INTEGER NOT NULL,
    daily_requests INTEGER NOT NULL,
    hours_per_day INTEGER NOT NULL,
    mean_service REAL NOT NULL,
    std_service REAL NOT NULL,
    distribution TEXT NOT NULL,
    current_staff INTEGER NOT NULL,
    peak_multiplier REAL NOT NULL,
    target_wait REAL NOT NULL,
    replications INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS simulation_runs(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id INTEGER,
    department_name TEXT,
    run_at TEXT,
    current_staff INTEGER,
    recommended_staff INTEGER,
    avg_wait REAL,
    ci_low REAL,
    ci_high REAL,
    utilization REAL,
    risk TEXT,
    replications INTEGER);
"""

FIELDS = ["name", "total_students", "daily_requests", "hours_per_day", "mean_service", "std_service",
          "distribution", "current_staff", "peak_multiplier", "target_wait", "replications"]

# name, students, daily requests, hours, mean svc, std svc, distribution, staff, peak, target wait, reps
SEED_DEPARTMENTS = [
    ("General Student Affairs", 12000, 180, 7, 6.0, 2.5, "Poisson", 5, 1.5, 15.0, 100),
    ("Admissions & Registration", 4500, 260, 7, 8.0, 3.0, "Poisson", 8, 1.6, 15.0, 100),
    ("Certificates & Transcripts", 8000, 90, 6, 10.0, 4.0, "Normal", 4, 1.3, 20.0, 100),
    ("Transfers & Military Education", 3500, 60, 6, 12.0, 5.0, "Uniform", 5, 1.2, 20.0, 100),
]


def hash_password(password: str) -> str:
    return hashlib.sha256((SALT + password).encode("utf-8")).hexdigest()


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    """Create tables and seed demo users and departments on first run."""
    with get_conn() as c:
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            c.executemany(
                "INSERT INTO users(username, password_hash, role) VALUES(?,?,?)",
                [("admin", hash_password("admin123"), "Admin"),
                 ("staff", hash_password("staff123"), "Staff Viewer")])
        if c.execute("SELECT COUNT(*) FROM departments").fetchone()[0] == 0:
            c.executemany(
                "INSERT INTO departments(" + ",".join(FIELDS) + ") VALUES(" + ",".join("?" * len(FIELDS)) + ")",
                SEED_DEPARTMENTS)


def authenticate(username: str, password: str):
    with get_conn() as c:
        row = c.execute("SELECT username, password_hash, role FROM users WHERE username=?",
                        (username,)).fetchone()
    if row and hmac.compare_digest(row["password_hash"], hash_password(password)):
        return {"username": row["username"], "role": row["role"]}
    return None


def get_departments():
    with get_conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM departments ORDER BY id").fetchall()]


def upsert_department(d: dict) -> int:
    """Insert or update a department. Raises sqlite3.IntegrityError on duplicate name."""
    vals = [str(d["name"]).strip(), int(d["total_students"]), int(d["daily_requests"]),
            int(d["hours_per_day"]), float(d["mean_service"]), float(d["std_service"]),
            str(d["distribution"]), int(d["current_staff"]), float(d["peak_multiplier"]),
            float(d["target_wait"]), int(d["replications"])]
    with get_conn() as c:
        if d.get("id"):
            c.execute("UPDATE departments SET " + ",".join(f + "=?" for f in FIELDS) + " WHERE id=?",
                      vals + [int(d["id"])])
            return int(d["id"])
        cur = c.execute("INSERT INTO departments(" + ",".join(FIELDS) + ") VALUES(" +
                        ",".join("?" * len(FIELDS)) + ")", vals)
        return int(cur.lastrowid)


def delete_department(dept_id: int):
    with get_conn() as c:
        c.execute("DELETE FROM departments WHERE id=?", (int(dept_id),))


def save_run(dept_id: int, name: str, an: dict):
    cur = an["current"]
    lo, hi = cur["wait_ci"]
    with get_conn() as c:
        c.execute(
            "INSERT INTO simulation_runs(department_id, department_name, run_at, current_staff, "
            "recommended_staff, avg_wait, ci_low, ci_high, utilization, risk, replications) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (int(dept_id), name, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), int(an["current_staff"]),
             int(an["recommended_staff"]), float(cur["wait_mean"]), float(lo), float(hi),
             float(cur["util_mean"]), an["risk"], int(cur["reps"])))


def get_runs(limit: int = 100) -> pd.DataFrame:
    with get_conn() as c:
        rows = c.execute("SELECT * FROM simulation_runs ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
    return pd.DataFrame([dict(r) for r in rows])
