@echo off
setlocal
cd /d "%~dp0"

set "PYTHONW="
for /f "delims=" %%P in ('python -c "import sys, pathlib; print(pathlib.Path(sys.executable).with_name('pythonw.exe'))" 2^>nul') do set "PYTHONW=%%P"
if not defined PYTHONW (
    for /f "delims=" %%P in ('python3 -c "import sys, pathlib; print(pathlib.Path(sys.executable).with_name('pythonw.exe'))" 2^>nul') do set "PYTHONW=%%P"
)
if not defined PYTHONW (
    echo Khong tim thay Python. Hay chay install.bat.
    pause
    exit /b 1
)
if not exist "%PYTHONW%" (
    echo Khong tim thay pythonw.exe. Hay kiem tra cai dat Python.
    pause
    exit /b 1
)

start "" "%PYTHONW%" "%~dp0main.py" --shutdown-flow
endlocal
