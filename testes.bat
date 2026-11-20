@echo off
REM Corre todos os testes e grava o registo em docs\sprint2\resultados-testes.xml
cd /d "%~dp0"
if not exist .venv (
  echo Corra primeiro iniciar.bat para criar o ambiente.
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pytest -v --junitxml=docs\sprint2\resultados-testes.xml
python ferramentas\registo_testes.py docs\sprint2\resultados-testes.xml
pause
