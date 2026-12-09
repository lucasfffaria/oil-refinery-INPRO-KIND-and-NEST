@echo off
rem Opens the interactive MCNP plotter on the reference deck, to check the geometry.
rem Useful commands at the plotter prompt (type them and press Enter):
rem   px -2100            (section at x = -2100 cm: HP turbine and MSRs)
rem   pz 1650             (top view at the height of the turbine axis)
rem   origin 0 1000 1400 extent 4500 3000
rem   px 0  origin 0 1000 1000 extent 3000 2000   (TB + PST building)
rem   label 0 1           (shows the cell numbers)
rem   end                 (exits)
setlocal
cd /d "%~dp0"
set "MCNP_EXE=mcnp6"
if exist "C:\MCNP630\Programa\mcnp-6.3.0-Windows\bin\mcnp6.exe" set "MCNP_EXE=C:\MCNP630\Programa\mcnp-6.3.0-Windows\bin\mcnp6.exe"
if not exist runs\plot mkdir runs\plot
copy /y decks\prod\T_HP_Rv60.i runs\plot\plotdeck.i >nul
cd runs\plot
"%MCNP_EXE%" ip inp=plotdeck.i
pause
