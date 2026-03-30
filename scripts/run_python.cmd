@echo off
setlocal

set "PWshExe=%ProgramFiles%\PowerShell\7\pwsh.exe"
if exist "%PWshExe%" goto run

set "PWshExe=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"

:run
"%PWshExe%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_python.ps1" %*
exit /b %errorlevel%
