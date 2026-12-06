@echo off
setlocal
pushd "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.14 -m venv .venv
    if errorlevel 1 goto :failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m sound_scope
if errorlevel 1 goto :failed
popd
exit /b 0
:failed
echo sound-scope could not start. See the error above.
pause
popd
exit /b 1
