@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment with Python 3.12...
    py -3.12 -m venv .venv
)
".venv\Scripts\python.exe" -c "import streamlit, numpy, scipy, pandas, plotly" >nul 2>&1
if errorlevel 1 (
    echo Installing requirements...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt --default-timeout=120 --retries 10
)
echo Starting the app... open http://localhost:8501 if the browser does not open.
".venv\Scripts\python.exe" -m streamlit run app.py
pause
