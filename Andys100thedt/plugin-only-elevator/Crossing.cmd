@echo off
setlocal
title LiftLab - Hoist Crossing
python "%~dp0play.py" --offline --crossing %*
set "LIFT_EXIT=%errorlevel%"
if not "%LIFT_EXIT%"=="0" if "%~1"=="" pause
exit /b %LIFT_EXIT%
