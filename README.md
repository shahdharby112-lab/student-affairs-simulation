# Smart Student Affairs Workforce & Crowd Management Simulation System

BAS221 Modeling & Simulation course project. 100% pure Python: Streamlit, SQLite3, NumPy, SciPy, Pandas, Plotly.

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit pages: login, Executive Dashboard, Simulation Studio (admin), Results & Reports |
| `database.py` | SQLite schema, auto-seeding, authentication, CRUD, run history |
| `simulation_engine.py` | Discrete-event multi-server queue, Monte Carlo replications, 95% CI, staffing recommendation, sensitivity |
| `ui_components.py` | Python-injected CSS theme, KPI cards, Plotly charts |
| `requirements.txt` | Dependencies |

## Demo logins

- Admin: `admin` / `admin123` (full access)
- Staff Viewer: `staff` / `staff123` (dashboard and reports only)

The database `student_affairs_sim.db` and four demo departments are created automatically on first run.

## Model summary

- **Entities:** student service requests. **Attributes:** department, arrival time, service time, peak factor.
- **Activity:** service. **Events:** arrival, service start, departure.
- **State variables:** busy staff, queue length, utilization (sampled every simulated minute).
- **Distributions:** Poisson (exponential service), Normal, Uniform.
- **Recommended staff:** smallest headcount with average wait <= 90% of the target and utilization <= 90%.
- **Gap** = Recommended - Current (positive = shortage).

## Run locally

Windows (PowerShell):

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

macOS / Linux:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Optional: force the light theme by creating `.streamlit/config.toml`:

```
[theme]
base = "light"
primaryColor = "#0D9488"
backgroundColor = "#F4F7FB"
secondaryBackgroundColor = "#FFFFFF"
textColor = "#0F294A"
```

## GitHub collaboration (6 members)

Team lead, once:

```
git init
printf ".venv/\n__pycache__/\n*.db\n.streamlit/secrets.toml\n" > .gitignore
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<org-or-user>/<repo>.git
git push -u origin main
```

Add the other five members under Settings > Collaborators. Each member:

```
git clone https://github.com/<org-or-user>/<repo>.git
cd <repo>
git checkout -b feature/<your-name>-<task>
# edit, then:
git add .
git commit -m "Describe your change"
git push -u origin feature/<your-name>-<task>
```

Open a Pull Request on GitHub, get one review, then merge into `main`. Run `git pull origin main` before starting new work.

Suggested split: (1) database.py, (2) simulation_engine.py, (3) dashboard page, (4) studio page, (5) results/reports and CSV, (6) testing, documentation and presentation.

## Free deployment (Streamlit Community Cloud)

1. Push the project to a public GitHub repository (`app.py` and `requirements.txt` in the repo root).
2. Go to https://share.streamlit.io and sign in with GitHub.
3. Click **Create app**, choose the repository, branch `main` and main file `app.py`.
4. Click **Deploy**. The first build installs `requirements.txt` and takes a few minutes.
5. Share the generated `https://<name>.streamlit.app` link in the presentation.

Note: the cloud filesystem is temporary, so the SQLite file resets when the app restarts. The demo data re-seeds automatically.
