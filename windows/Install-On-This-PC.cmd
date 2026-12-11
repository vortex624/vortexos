@echo off
rem Apply VortexOS to the Windows you're using now - no reinstall needed.
title VortexOS for Windows
echo.
echo   VortexOS for Windows
echo   --------------------
echo   This applies the VortexOS look (black + purple liquid glass, Vortex wallpaper)
echo   and installs the Vortex Setup app. Your files and apps are not touched.
echo   Undo any time: Settings ^> Personalization ^> Themes ^> Windows.
echo.
pause
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0payload\Apply-VortexTheme.ps1" -FirstRun
