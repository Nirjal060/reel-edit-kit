@echo off
rem Double-click to install the reel-edit kit on Windows (asks for the kit password, then Yes / Not now for each tool).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0get.ps1"
pause
