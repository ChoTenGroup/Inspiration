@echo off
setlocal
title LiftLab - Three Stops
python "%~dp0play.py" --offline --multi %*
set "LIFT_EXIT=%errorlevel%"
if not "%LIFT_EXIT%"=="0" if "%~1"=="" pause
exit /b %LIFT_EXIT%
