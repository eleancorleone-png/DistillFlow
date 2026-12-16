@echo off
setlocal
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -File "%~dp0Open-DistillFlowDevWizard.ps1"
echo.
echo Press any key to close this window.
pause >nul
