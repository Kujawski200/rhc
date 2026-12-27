@echo off
chcp 65001 >nul
title Right Hand Coach - publikacja
cd /d "%~dp0"
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Nie znaleziono Pythona. Zainstaluj go poleceniem: winget install Python.Python.3.14
  pause
  exit /b 1
)
%PY% publikuj.py %*
echo.
pause
