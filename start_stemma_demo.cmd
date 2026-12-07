@echo off
setlocal
cd /d "%~dp0"
rem Spusti Stemmu a pred startem obnovi demo ucty a demo data (prepinac -Demo).
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_stemma_test.ps1" -Demo
if errorlevel 1 pause
