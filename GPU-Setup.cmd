@echo off
setlocal
cd /d "%~dp0"
set "device=gpu"
if /I "%~1"=="cpu" set "device=cpu"
echo Selecta 2 - %device% - WSL 2
if /I "%device%"=="gpu" echo Initial setup downloads about 2 GB.
wsl.exe --exec bash -c "exit 0"
if errorlevel 1 (
  echo Ubuntu is missing in WSL. Installation may require a restart.
  choice /M "Install WSL and Ubuntu now"
  if errorlevel 2 exit /b 1
  powershell.exe -NoProfile -Command "Start-Process wsl.exe -Verb RunAs -ArgumentList '--install -d Ubuntu' -Wait"
  echo Open Ubuntu after installation, create a user and run setup again.
  pause
  exit /b 0
)
wsl.exe --exec bash gpu.sh setup %device%
if errorlevel 1 (
  echo Setup failed. Check the message above.
) else (
  echo Device ready. Return to Selecta and click Check again.
)
pause
