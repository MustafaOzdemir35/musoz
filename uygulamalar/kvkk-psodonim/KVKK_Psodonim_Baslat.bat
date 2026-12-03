@echo off
setlocal
cd /d "%~dp0"
title KVKK Psodonimlestirme Araci

rem --- Python'u bul ---
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python bulunamadi.
  echo https://www.python.org/downloads/ adresinden Python 3 kurun.
  echo Kurulumda "Add python.exe to PATH" kutusunu isaretleyin.
  pause
  exit /b 1
)

rem --- Gerekli paketler (ilk calistirmada bir kez kurulur) ---
%PY% -c "import pandas, openpyxl" >nul 2>nul
if errorlevel 1 (
  echo Gerekli paketler kuruluyor, bu bir kez yapilir...
  %PY% -m pip install --user -r requirements.txt
  if errorlevel 1 (
    echo Paketler kurulamadi. Internet baglantinizi kontrol edin.
    pause
    exit /b 1
  )
)

rem --- Pencereyi ac (surukle-birak ile dosya verilebilir) ---
set "PYW=pyw -3"
where pyw >nul 2>nul || set "PYW=pythonw"
start "" %PYW% "%~dp0psodonim_pencere.pyw" %*
endlocal
