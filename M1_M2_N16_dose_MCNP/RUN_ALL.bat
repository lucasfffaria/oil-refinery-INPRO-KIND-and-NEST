@echo off
setlocal EnableExtensions EnableDelayedExpansion
title MCNP6.3 campaign - N-16 (cogeneration BWR SMR x refinery)
cd /d "%~dp0"

rem ======================= CONFIGURATION =======================
rem MCNP executable. Leave "mcnp6" if it is already on the PATH, or
rem enter the full path of mcnp6.exe.
set "MCNP_EXE=mcnp6"
rem MCNP threads (always 20)
set "TASKS=20"
rem Target relative error at the decisive receptors (+y at 100-500 m)
set "TARGET_ERR=0.05"
rem Floor on the histories per case (the same as the cases already run)
set "MIN_NPS=2e7"
rem Cap on the time per production case, in minutes (wall time)
set "MAX_MIN=60"
rem =============================================================

echo.
echo ==============================================================
echo  MCNP6.3 campaign - N-16 dose (direct + skyshine)  [v3.1]
echo  Cogeneration BWR SMR co-located with an oil refinery
echo  Folder: %CD%
echo ==============================================================
echo.
echo  TIP: pause Windows Update before leaving the PC (Settings ^>
echo  Windows Update ^> Pause updates).
echo  Run ONE campaign at a time on this PC: two copies with the same
echo  cases repeat the same histories (same seed).
echo.

rem ---------- find MCNP ----------
set "MCNP_OK="
if exist "%MCNP_EXE%" set "MCNP_OK=1"
if not defined MCNP_OK (
  where /q %MCNP_EXE% >nul 2>&1 && set "MCNP_OK=1"
)
for %%M in ("C:\mcnp6\mcnp-6.3.0-Windows\bin\mcnp6.exe" "C:\MCNP630\Programa\mcnp-6.3.0-Windows\bin\mcnp6.exe" "C:\MCNP630\Programa\mcnp-6.3.0-Windows\mcnp6.exe") do (
  if not defined MCNP_OK if exist "%%~M" (
    set "MCNP_EXE=%%~M"
    set "MCNP_OK=1"
  )
)
if not defined MCNP_OK (
  echo [ERROR] MCNP not found. Edit MCNP_EXE at the top of this file.
  pause
  exit /b 1
)
echo MCNP ...: %MCNP_EXE%

rem ---------- DATAPATH (data libraries) ----------
if not defined DATAPATH (
  if exist "C:\MCNP630\Dados\MCNP_DATA\xsdir" set "DATAPATH=C:\MCNP630\Dados\MCNP_DATA"
  if exist "C:\MCNP630\Dados\MCNP_DATA\xsdir_mcnp6.3" set "DATAPATH=C:\MCNP630\Dados\MCNP_DATA"
)
echo DATAPATH: %DATAPATH%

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

if defined PY (
  echo Python .: !PY!
  echo.
  echo Steps: 0 geometry tests / 1 pilots / 2 production / 3 figures
  echo Completed cases are skipped; an interrupted case is redone.
  echo Order: cases without production first, then the refinements - completed
  echo cases with fewer than %MIN_NPS% histories, run again with more.
  echo The old result is replaced only when the new one finishes.
  echo The log is in runs\campaign_log.txt.
  echo.
  "!PY!" tools\run_campaign.py --mcnp "%MCNP_EXE%" --tasks %TASKS% --target-err %TARGET_ERR% --min-nps %MIN_NPS% --max-min %MAX_MIN%
) else (
  echo [WARNING] Python not found: simple mode, with the fixed NPS of the decks.
  call :SIMPLES
)
echo.
echo End. Results in "%CD%\results" and MCNP outputs in "%CD%\runs".
pause
exit /b 0

:SIMPLES
for %%F in (decks\geotest\*.i decks\prod\*.i) do (
  set "CASO=%%~nF"
  if not exist "runs\simple\!CASO!\!CASO!.m" (
    if not exist "runs\simple\!CASO!" mkdir "runs\simple\!CASO!"
    copy /y "%%F" "runs\simple\!CASO!\!CASO!.i" >nul
    pushd "runs\simple\!CASO!"
    del /q "!CASO!.o" "!CASO!.r" "!CASO!.m" 2>nul
    echo === !CASO! ===
    "%MCNP_EXE%" inp=!CASO!.i outp=!CASO!.o runtpe=!CASO!.r mctal=!CASO!.m tasks %TASKS%
    popd
  )
)
exit /b 0
