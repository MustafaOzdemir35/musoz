@echo off
REM SEUA - tek tikla baslatma
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo Ilk kurulum: sanal ortam olusturuluyor...
  py -3.11 -m venv .venv || python -m venv .venv
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)
start "" .venv\Scripts\pythonw.exe -m seua
