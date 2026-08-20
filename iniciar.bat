@echo off
setlocal
cd /d "%~dp0"

echo === Lume - Radar de Leads (scraping local) ===
echo.

set "PY=%~dp0.venv\Scripts\python.exe"

if not exist "%PY%" (
    echo [1/4] Criando ambiente virtual...
    python -m venv .venv
)

echo [2/4] Instalando dependencias...
"%PY%" -m pip install --upgrade pip >nul 2>&1
"%PY%" -m pip install -r requirements.txt

echo [3/4] Instalando Chromium do Playwright (primeira vez ~150MB)...
"%PY%" -m playwright install chromium

echo [4/4] Iniciando o servidor...
echo.
echo Abra o navegador em: http://localhost:5000
echo (para parar, feche esta janela)
echo.
"%PY%" app.py
pause