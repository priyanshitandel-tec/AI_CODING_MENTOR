@echo off
echo ==========================================
echo       AI CODING MENTOR - START
echo ==========================================

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo Installing requirements...
python -m pip install --upgrade pip
pip install -r requirements.txt

echo.
echo Starting Streamlit...
streamlit run app.py

pause
