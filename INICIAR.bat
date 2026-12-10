@echo off
rem RadioPases - Copyright (C) 2026 HJ8MEC - GPL-3.0-or-later - ver LICENSE y NOTICE
chcp 65001 >nul
title RadioPases
cd /d "%~dp0"
set "RC=C:\ProgramData\radioconda"
if not exist "%RC%\python.exe" set "RC=%USERPROFILE%\radioconda"
if not exist "%RC%\python.exe" (
  echo No encuentro radioconda. Instala radioconda: https://github.com/ryanvolz/radioconda
  pause & exit /b 1
)
set "PATH=%RC%;%RC%\Library\bin;%RC%\Scripts;%PATH%"
"%RC%\python.exe" run.py
pause
