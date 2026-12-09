@echo off
setlocal EnableExtensions EnableDelayedExpansion
title NEST - process steam cost (REDUC)
cd /d "%~dp0"

echo.
echo ==============================================================
echo  Process steam cost with the NEST 5.2 engine  [v1]
echo  Folder: %CD%
echo ==============================================================
echo.

rem ---------- NEST: project folder and the PHP bundled with NEST ----------
rem NEST (IAEA) is not redistributed with this material. By default it is searched for in
rem ..\..\Ferramentas_IAEA\NEST; set NEST_APP before running to use another installation
rem (resources\app folder of NEST).
if not defined NEST_APP set "NEST_APP=%~dp0..\..\Ferramentas_IAEA\NEST\app-5.2.0\resources\app"
if not exist "%NEST_APP%\project\Api\Classes\NestCalculation.class.php" (
  echo [ERROR] NEST not found in %NEST_APP%
  echo         Set the variable NEST_APP to the resources\app folder of NEST or edit this file.
  pause
  exit /b 1
)
set "NEST_PROJECT=%NEST_APP%\project"
set "PHP=%NEST_APP%\php\win32\php-7.4.7\php.exe"
if not exist "!PHP!" (
  echo [ERROR] PHP of NEST not found at !PHP!
  pause
  exit /b 1
)
echo NEST ...: %NEST_PROJECT%
echo PHP ....: !PHP!
"!PHP!" -r "echo 'PHP version: ' . PHP_VERSION . PHP_EOL;"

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

rem ---------- packages: iapws and numpy ----------
"!PY!" -c "import iapws, numpy" 1>nul 2>nul
if errorlevel 1 (
  echo Installing iapws and numpy - first run only, needs internet...
  "!PY!" -m pip install iapws numpy
  "!PY!" -c "import iapws, numpy" 1>nul 2>nul
  if errorlevel 1 "!PY!" -m pip install --user iapws numpy
)
"!PY!" -c "import iapws, numpy"
if errorlevel 1 (
  echo.
  echo [ERROR] The Python above cannot import iapws/numpy. See the message above.
  pause
  exit /b 1
)

echo.
echo Running the NEST engine - a few seconds...
echo.
"!PY!" m4b_steam_cost_nest.py
if errorlevel 1 (
  echo.
  echo [ERROR] The calculation stopped with an error. See the message above.
  pause
  exit /b 1
)

rem ---------- install the cases in the NEST interface ----------
set "DEST=%NEST_PROJECT%\Storage\admin"
for %%C in (REDUC_SMR_LUEC REDUC_heat_cost) do (
  if exist "nest_cases\%%C" xcopy /E /I /Y /Q "nest_cases\%%C" "%DEST%\%%C" >nul
)
echo.
echo Done. Results in results\ (summary_m4b.md, m4b_steam_cost.csv, m4b_summary.json).
echo The cases REDUC_SMR_LUEC and REDUC_heat_cost were copied to:
echo   %DEST%
echo Open nest.exe and choose one of them on the start page to see the results in the interface.
start "" "results"
pause
