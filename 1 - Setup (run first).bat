@echo off
setlocal
pushd "%~dp0"
echo Setting up scopesonic in this folder, then starting it.
echo You only need to run this once. After that, start scopesonic with
echo "2 - Launch scopesonic.vbs".
echo Nothing is installed outside this folder. This first run downloads the
echo libraries scopesonic needs and takes a minute.
echo (Run this again after updating scopesonic, or if it won't start.)
echo.
if not exist ".venv\Scripts\python.exe" (
    py -3.14 -m venv .venv
    if errorlevel 1 goto :failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m scopesonic
if errorlevel 1 goto :failed
popd
exit /b 0
:failed
echo scopesonic could not start. See the error above.
pause
popd
exit /b 1
