@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Module 4 - steam transport from the SMR to the refinery
cd /d "%~dp0"

echo.
echo ==============================================================
echo  Module 4 - steam transport SMR -^> refinery  [v2]
echo  Folder: %CD%
echo ==============================================================
echo.

rem ---------- find Python (Anaconda/Miniconda/PATH) ----------
set "PY="
for %%D in ("%USERPROFILE%\miniconda3" "%USERPROFILE%\miniforge3" "%USERPROFILE%\anaconda3" "%LOCALAPPDATA%\anaconda3" "%LOCALAPPDATA%\miniconda3" "%ProgramData%\anaconda3" "%ProgramData%\miniconda3") do (
  if not defined PY if exist "%%~D\python.exe" set "PY=%%~D\python.exe"
)
if not defined PY (
  for /f "delims=" %%P in ('where python 2^>nul') do (
    if not defined PY (
      echo %%P | find /i "WindowsApps" >nul || set "PY=%%P"
    )
  )
)
if not defined PY (
  echo [ERROR] Python not found. Install Anaconda or edit this file.
  pause
  exit /b 1
)
echo Python .: !PY!

rem ---------- packages: iapws and numpy (required), matplotlib (figures) ----------
"!PY!" -c "import iapws, numpy" 1>nul 2>nul
if errorlevel 1 (
  echo Installing iapws and numpy - first run only, needs internet...
  "!PY!" -m pip install iapws numpy
  "!PY!" -c "import iapws, numpy" 1>nul 2>nul
  if errorlevel 1 "!PY!" -m pip install --user iapws numpy
)
"!PY!" -c "import matplotlib" 1>nul 2>nul
if errorlevel 1 (
  echo Installing matplotlib for the figures - first run only...
  "!PY!" -m pip install matplotlib
  "!PY!" -c "import matplotlib" 1>nul 2>nul
  if errorlevel 1 "!PY!" -m pip install --user matplotlib
)
"!PY!" -c "import iapws, numpy"
if errorlevel 1 (
  echo.
  echo [ERROR] The Python above cannot import iapws/numpy. See the message above.
  pause
  exit /b 1
)
"!PY!" -c "import matplotlib" 1>nul 2>nul
if errorlevel 1 echo [WARNING] matplotlib not found: the model runs, but without the figures.
echo.
echo Running the model - 30 s to 2 min...
echo.
"!PY!" m4_steam.py
if errorlevel 1 (
  echo.
  echo [ERROR] The model stopped with an error. See the message above.
  pause
  exit /b 1
)
echo.
echo Done. Results in results\  - summary_m4.md, .csv tables and figures\
if exist "results\figures\M4_window.png" start "" "results\figures\M4_window.png"
pause
