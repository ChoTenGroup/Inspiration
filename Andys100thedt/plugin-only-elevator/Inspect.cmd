@echo off
setlocal
title LiftLab - Maintenance Route
python "%~dp0play.py" --offline --route %*
set "LIFT_EXIT=%errorlevel%"
if not "%LIFT_EXIT%"=="0" if "%~1"=="" pause
exit /b %LIFT_EXIT%
