@echo off
REM Arranca o RotaCerta como SERVIDOR da central: os outros PCs e os telemoveis no mesmo Wi-Fi/rede
REM abrem-no no browser pelo endereco mostrado abaixo. Guia completo: docs\implantacao.md
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo A criar o ambiente Python pela primeira vez...
  py -3 -m venv .venv || python -m venv .venv
)
call .venv\Scripts\activate.bat
python -c "import fastapi, uvicorn, multipart, pdfplumber" 2>nul || (
  echo A instalar as dependencias...
  python -m pip install -r requirements.txt || goto erro
)
python -c "import ortools.constraint_solver.pywrapcp" 2>nul || goto ortools

REM Endereco deste PC na rede local (ignora adaptadores virtuais). Pode ser fixado com: set ROTACERTA_IP=192.168.1.50
set "IP=%ROTACERTA_IP%"
if not defined IP for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$a = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } | Select-Object -First 1; if ($a) { $a.IPv4Address.IPAddress }"`) do set "IP=%%i"
if not defined IP (
  echo Nao foi possivel descobrir o endereco deste PC na rede. Esta ligado ao Wi-Fi ou ao cabo?
  goto erro
)
set "ROTACERTA_ENDERECO=http://%IP%:8000"

REM A firewall do Windows tem de deixar entrar ligacoes na porta 8000 (so em rede privada).
netsh advfirewall firewall show rule name="RotaCerta" >nul 2>&1 || (
  echo.
  echo ATENCAO: a firewall do Windows ainda nao deixa os telemoveis entrar.
  echo Peca ao administrador do PC para abrir uma "Linha de comandos" COMO ADMINISTRADOR e escrever:
  echo   netsh advfirewall firewall add rule name="RotaCerta" dir=in action=allow protocol=TCP localport=8000 profile=private
  echo E confirmar que a rede do quartel esta como "Rede privada" nas definicoes de rede do Windows.
  echo.
)

echo.
echo ================================================================
echo   RotaCerta a funcionar como servidor da central
echo   Nos outros PCs e telemoveis (mesma rede), abrir:
echo.
echo       %ROTACERTA_ENDERECO%
echo.
echo   NAO FECHE ESTA JANELA nem desligue o PC (Ctrl+C para parar).
echo ================================================================
echo.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 90;$i++){try{Invoke-WebRequest -UseBasicParsing http://localhost:8000/api/saude ^| Out-Null; Start-Process '%ROTACERTA_ENDERECO%'; break}catch{Start-Sleep -Seconds 1}}"
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
if errorlevel 1 goto erro
goto fim
:ortools
echo.
echo O Windows bloqueou o OR-Tools (o motor de distribuicao). Normalmente e o "Smart App Control".
echo Veja a seccao "Windows bloqueia o OR-Tools" no README.
pause
goto fim
:erro
echo.
echo Ocorreu um erro. Tire um print desta janela e envie-o.
pause
:fim
