@echo off
setlocal
pushd "%~dp0"
title scopesonic setup
echo Setting up scopesonic in this folder, then starting it.
echo You only need to run this once. After that, start scopesonic with
echo "2 - Windows launch scopesonic.vbs".
echo Nothing is installed outside this folder.
echo (Run this again after updating scopesonic, or if it won't start.)
echo.
rem Center "[ Loading... ]" in the window. It's the last line while a slow step
rem runs, so it sits at the bottom of the text until the step prints something.
call :center_loading
if not exist ".venv\Scripts\python.exe" (
    title scopesonic setup - Loading... step 1 of 3
    echo [1/3] Creating the Python environment. This takes up to a minute
    echo       and shows nothing while it works...
    echo.
    echo %loading%
    py -3.14 -m venv .venv
    if errorlevel 1 goto :failed
    echo       Done.
) else (
    echo [1/3] Python environment already set up.
)
echo.
title scopesonic setup - Loading... step 2 of 3
echo [2/3] Downloading and checking libraries. This is a few hundred MB and can
echo       take several minutes on a slow connection...
echo.
echo %loading%
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed
echo.
title scopesonic is running - closing this window closes scopesonic
echo [3/3] Starting scopesonic. Leave this window open while it runs:
echo       closing it closes scopesonic too.
".venv\Scripts\python.exe" -m scopesonic
if errorlevel 1 goto :failed
popd
exit /b 0
:failed
title scopesonic setup failed
echo scopesonic could not start. See the error above.
pause
popd
exit /b 1

:center_loading
rem Read the window width from "mode con"; fall back to the usual 120 columns.
set "columns=120"
for /f "tokens=2 delims=:" %%c in ('mode con ^| findstr /r /c:"Col"') do set /a "columns=%%c" 2>nul
set /a "padding=(columns - 14) / 2"
if %padding% lss 0 set "padding=0"
set "loading="
for /l %%i in (1,1,%padding%) do call set "loading=%%loading%% "
set "loading=%loading%[ Loading... ]"
exit /b
