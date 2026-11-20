@echo off
REM Arranca o RotaCerta no Windows: cria o ambiente na primeira vez e abre o browser.
cd /d "%~dp0"
if not exist .venv (
  echo A criar o ambiente Python pela primeira vez...
  py -3 -m venv .venv || python -m venv .venv
  call .venv\Scripts\activate.bat
  python -m pip install --upgrade pip
  pip install -r requirements.txt
) else (
  call .venv\Scripts\activate.bat
)
start "" http://localhost:8000
python -m uvicorn backend.app.main:app --port 8000
