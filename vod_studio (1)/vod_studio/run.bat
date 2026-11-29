@echo off
REM Avvio rapido su Windows: crea l'ambiente virtuale (solo la prima volta) e lancia l'app.
cd /d "%~dp0"
if not exist .venv (
    py -m venv .venv
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip
    pip install -r requirements.txt
) else (
    call .venv\Scripts\activate.bat
)
streamlit run app.py
