@echo off
REM Belge asistani - tek tikla baslatma (Claude Agent SDK; internet gerekir)
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv-asistan\Scripts\python.exe (
  echo Ilk kurulum: sanal ortam olusturuluyor...
  py -3.11 -m venv .venv-asistan || python -m venv .venv-asistan
  .venv-asistan\Scripts\python.exe -m pip install -r belge_asistani\requirements.txt
)
.venv-asistan\Scripts\python.exe -m belge_asistani %*
pause
