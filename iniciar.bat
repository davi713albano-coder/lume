@echo off
cd /d "%~dp0"

echo === Farol - Radar de Leads (v2, scraping local) ===
echo.

if not exist ".venv" (
    echo [1/4] Criando ambiente virtual...
    python -m venv .venv
)

echo [2/4] Instalando dependencias...
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul 2>&1
pip install -r requirements.txt

echo [3/4] Instalando Chromium do Playwright (primeira vez ~150MB)...
call .venv\Scripts\playwright.exe install chromium

echo [4/4] Iniciando o servidor...
echo.
echo Abra o navegador em: http://localhost:5000
echo (para parar, feche esta janela)
echo.
python app.py
pause