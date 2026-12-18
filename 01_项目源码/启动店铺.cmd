@echo off
setlocal
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
if defined OPC_PYTHON if exist "%OPC_PYTHON%" goto launch
if exist "%USERPROFILE%\miniconda3\python.exe" (
  set "OPC_PYTHON=%USERPROFILE%\miniconda3\python.exe"
  goto launch
)
if exist "%USERPROFILE%\anaconda3\python.exe" (
  set "OPC_PYTHON=%USERPROFILE%\anaconda3\python.exe"
  goto launch
)
where py.exe >nul 2>&1
if not errorlevel 1 (
  py -3 -B "server.py" --open %*
  goto end
)
for /f "delims=" %%P in ('where python.exe 2^>nul ^| findstr /i /v "WindowsApps"') do (
  set "OPC_PYTHON=%%P"
  goto launch
)
echo Install Python 3.10+ with SQLite or set OPC_PYTHON to python.exe.
pause
exit /b 1
:launch
"%OPC_PYTHON%" -B "server.py" --open %*
:end
set "OPC_EXIT=%ERRORLEVEL%"
if not "%OPC_EXIT%"=="0" pause
endlocal & exit /b %OPC_EXIT%
