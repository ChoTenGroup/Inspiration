@echo off
setlocal
title LiftLab - Paper 26.2
python "%~dp0play.py" --offline --ride slow %*
set "LIFT_EXIT=%errorlevel%"
if not "%LIFT_EXIT%"=="0" if "%~1"=="" pause
exit /b %LIFT_EXIT%
