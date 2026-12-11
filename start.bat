@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run setup.bat first.
  exit /b 1
)
if /i "%~1"=="demo" (
  ".venv\Scripts\python.exe" -m scripts.manage serve --demo %2 %3 %4 %5 %6 %7 %8 %9
) else (
  ".venv\Scripts\python.exe" -m scripts.manage serve %*
)
exit /b %errorlevel%
