@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul
title EffMeet first-time setup
echo Creating a local Python virtual environment for this PC...
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_env.ps1"
set "EXITCODE=!ERRORLEVEL!"
if "!EXITCODE!"=="0" goto ok
echo.
echo [FAIL] Setup failed with exit code !EXITCODE!.
echo Keep this window open, check Python and the network, then retry.
echo.
pause
exit /b !EXITCODE!

:ok
echo.
echo [OK] The local virtual environment is ready.
echo You can now double-click the experiment console launcher.
echo.
pause
