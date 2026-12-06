@echo off
setlocal
cd /d "%~dp0"

echo [CODE STREAK] Dang tim Python...
set "PYTHON_CMD="

where python >nul 2>nul
if not errorlevel 1 set "PYTHON_CMD=python"

if not defined PYTHON_CMD (
    where python3 >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=python3"
)

if not defined PYTHON_CMD (
    where py >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=py -3"
)

if not defined PYTHON_CMD (
    echo Khong tim thay Python trong PATH.
    pause
    exit /b 1
)

echo Dang dung lenh: %PYTHON_CMD%
%PYTHON_CMD% --version
if errorlevel 1 (
    echo Khong the chay Python.
    pause
    exit /b 1
)

echo.
echo [1/2] Dang cai PySide6...
%PYTHON_CMD% -m pip install -r requirements.txt
if errorlevel 1 (
    echo Cai PySide6 that bai.
    pause
    exit /b 1
)

echo.
echo [2/3] Dang tao shortcut chay nen, khong mo cua so CMD...
for /f "delims=" %%P in ('%PYTHON_CMD% -c "import sys, pathlib; print(pathlib.Path(sys.executable).with_name('pythonw.exe'))"') do set "PYTHONW=%%P"
if not exist "%PYTHONW%" (
    echo Khong tim thay pythonw.exe: "%PYTHONW%"
    echo Ung dung van co the chay bang run.bat.
    pause
    exit /b 1
)

set "APP_DIR=%~dp0"
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup\CODE STREAK.lnk')); $s.TargetPath=$env:PYTHONW; $s.Arguments=('"' + $env:APP_DIR + 'main.py' + '"'); $s.WorkingDirectory=$env:APP_DIR; $s.IconLocation=(Join-Path $env:APP_DIR 'flame.ico') + ',0'; $s.Save()"
if errorlevel 1 (
    echo Khong tao duoc shortcut tu khoi dong.
    pause
    exit /b 1
)

echo.
echo [3/3] Dang tao shortcut TAT MAY ^& LUU STREAK tren Desktop...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws=New-Object -ComObject WScript.Shell; $desktop=[Environment]::GetFolderPath('Desktop'); $s=$ws.CreateShortcut((Join-Path $desktop 'TAT MAY va LUU STREAK.lnk')); $s.TargetPath=(Join-Path $env:APP_DIR 'run_shutdown.bat'); $s.WorkingDirectory=$env:APP_DIR; $s.Description='Xac nhan hoc tap va luu CODE STREAK truoc khi tat may'; $s.IconLocation=(Join-Path $env:APP_DIR 'flame.ico') + ',0'; $s.Save()"
if errorlevel 1 (
    echo Khong tao duoc shortcut Desktop. Ban van co the mo run_shutdown.bat thu cong.
)

echo.
echo [4/4] Dang tao widget streak va shortcut tu khoi dong...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws=New-Object -ComObject WScript.Shell; $desktop=[Environment]::GetFolderPath('Desktop'); $w=$ws.CreateShortcut((Join-Path $desktop 'CODE STREAK Widget.lnk')); $w.TargetPath=(Join-Path $env:APP_DIR 'run_widget.bat'); $w.WorkingDirectory=$env:APP_DIR; $w.Description='Hien thi so ngay streak tren Desktop'; $w.IconLocation=(Join-Path $env:APP_DIR 'flame.ico') + ',0'; $w.Save(); $a=$ws.CreateShortcut((Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup\CODE STREAK.lnk')); $a.TargetPath=$env:PYTHONW; $a.Arguments=('"' + (Join-Path $env:APP_DIR 'main.py') + '" --widget'); $a.WorkingDirectory=$env:APP_DIR; $a.IconLocation=(Join-Path $env:APP_DIR 'flame.ico') + ',0'; $a.Save()"
if errorlevel 1 echo Khong tao duoc shortcut widget tu khoi dong.

echo.
echo Cai dat thanh cong! Widget streak se tu khoi dong khi dang nhap Windows.
echo Shortcut Desktop: CODE STREAK Widget.
echo Shortcut tat may: TAT MAY va LUU STREAK.
pause
endlocal
