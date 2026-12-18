@echo off
rem Double-click to set up segue on Windows (first time) and open it in your browser.
rem Each run also updates segue. Needs only an internet connection: it installs uv, which brings its own Python.
if "%SEGUE_SOURCE%"=="" set "SEGUE_SOURCE=https://github.com/SophieLucassen/segue/archive/refs/heads/main.zip"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
set PYTHONUTF8=1

where uv >nul 2>&1
if errorlevel 1 (
  echo Installing uv ^(a small tool that installs Python programs^)...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
  if errorlevel 1 goto fail
)

echo Installing or updating segue ^(a minute or two the first time^)...
uv tool install --reinstall-package segue-video "%SEGUE_SOURCE%"
if errorlevel 1 (
  where segue >nul 2>&1
  if errorlevel 1 goto fail
  echo Couldn't check for updates, so using the version you have.
)

echo.
echo Checking everything segue needs:
segue doctor
if errorlevel 1 goto fail

echo.
echo Opening segue in your browser. Close this window to stop it.
segue ui %*
if errorlevel 1 goto fail
exit /b 0

:fail
echo.
echo Something went wrong ^(see above^).
pause
exit /b 1
