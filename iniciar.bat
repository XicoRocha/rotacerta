@echo off
REM Arranca o RotaCerta no Windows: cria o ambiente na primeira vez e abre o browser quando o servidor estiver pronto.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo A criar o ambiente Python pela primeira vez...
  py -3 -m venv .venv || python -m venv .venv
)
call .venv\Scripts\activate.bat
python -c "import fastapi, uvicorn, multipart, pdfplumber" 2>nul || (
  echo A instalar as dependencias...
  REM "python -m pip" em vez de "pip.exe": o Windows (Smart App Control) pode bloquear o pip.exe
  python -m pip install -r requirements.txt || goto erro
)
python -c "import ortools.constraint_solver.pywrapcp" 2>nul || goto ortools
echo.
echo A arrancar o RotaCerta... o browser abre sozinho quando estiver pronto.
echo NAO FECHE ESTA JANELA enquanto estiver a usar a aplicacao (Ctrl+C para parar).
echo.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 90;$i++){try{Invoke-WebRequest -UseBasicParsing http://localhost:8000/api/saude ^| Out-Null; Start-Process 'http://localhost:8000'; break}catch{Start-Sleep -Seconds 1}}"
python -m uvicorn backend.app.main:app --port 8000
if errorlevel 1 goto erro
goto fim
:ortools
echo.
echo O Windows bloqueou o OR-Tools (o motor de distribuicao). Normalmente e o "Smart App Control":
echo Seguranca do Windows - Controlo de aplicacoes e browser - Smart App Control.
echo Veja as alternativas no README, seccao "Windows bloqueia o OR-Tools".
pause
goto fim
:erro
echo.
echo Ocorreu um erro. Tire um print desta janela e envie-o.
pause
:fim
