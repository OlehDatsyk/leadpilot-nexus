@echo off
setlocal EnableExtensions EnableDelayedExpansion
title LeadPilot Nexus - Server Launcher

echo ============================================================
echo   LeadPilot Nexus - AI Lead Management ^& Sales Automation
echo   (Was made by Oleh Datsyk)
echo ============================================================
echo.

REM ---------------------------------------------------------------
REM 1. Move to the project directory (folder this script lives in)
REM ---------------------------------------------------------------
cd /d "%~dp0"
echo [1/12] Working directory: %cd%

REM ---------------------------------------------------------------
REM 2. Check that app.py exists
REM ---------------------------------------------------------------
if not exist "app.py" (
    echo.
    echo ERROR: app.py was not found in this folder.
    echo Please make sure this script is inside the LeadPilot Nexus project folder.
    echo.
    pause
    exit /b 1
)
echo [2/12] app.py found.

REM ---------------------------------------------------------------
REM 3. Check Python is installed
REM ---------------------------------------------------------------
where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo ERROR: Python was not found on PATH.
    echo Please install Python 3.11+ from https://www.python.org/downloads/
    echo and make sure "Add Python to PATH" is checked during installation.
    echo.
    pause
    exit /b 1
)
echo [3/12] Python found.

REM ---------------------------------------------------------------
REM 4/5/6. Detect existing venv, check it isn't broken/copied, recreate if needed
REM
REM NOTE: we deliberately never rely on "venv\Scripts\activate.bat" in
REM this script. On some machines (notably folders synced by OneDrive,
REM where files inside venv\Scripts can be lazily-hydrated cloud
REM placeholders) calling activate.bat fails with "is not recognized as
REM an internal or external command" even though the venv itself is
REM perfectly fine. Calling "venv\Scripts\python.exe" directly for
REM every step avoids that problem entirely and is just as correct.
REM ---------------------------------------------------------------
set "VENV_PY=%cd%\venv\Scripts\python.exe"
set VENV_OK=0

if exist "%VENV_PY%" (
    "%VENV_PY%" -c "import sys" >nul 2>nul
    if not errorlevel 1 (
        set VENV_OK=1
    )
)

if "%VENV_OK%"=="1" (
    echo [4/12] Existing virtual environment looks valid.
) else (
    if exist "venv" (
        echo [4/12] Existing virtual environment looks broken, incomplete, or was copied from another machine.
        echo         Removing and recreating it...
        rmdir /s /q "venv" 2>nul
    ) else (
        echo [4/12] No virtual environment found.
    )
    echo         Creating a new virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo.
        echo ERROR: Failed to create the virtual environment.
        echo.
        pause
        exit /b 1
    )
    if not exist "%VENV_PY%" (
        echo.
        echo ERROR: Virtual environment was created but "%VENV_PY%" is still missing.
        echo This can happen if OneDrive, an antivirus tool, or a permissions issue is
        echo blocking file creation in this folder. Try moving the project outside of
        echo any OneDrive-synced folder ^(e.g. to C:\LeadPilotNexus^) and running this
        echo script again.
        echo.
        pause
        exit /b 1
    )
)

REM ---------------------------------------------------------------
REM 7. "Activate" the environment -- in practice this means using the
REM    venv's own python.exe directly for every subsequent command,
REM    which is more reliable on Windows than sourcing activate.bat.
REM ---------------------------------------------------------------
echo [5/12] Using virtual environment interpreter: %VENV_PY%

REM ---------------------------------------------------------------
REM 8. Upgrade pip
REM ---------------------------------------------------------------
echo [6/12] Upgrading pip...
"%VENV_PY%" -m pip install --upgrade pip >nul 2>nul

REM ---------------------------------------------------------------
REM 9. Install requirements.txt
REM ---------------------------------------------------------------
echo [7/12] Installing dependencies from requirements.txt (this can take a minute)...
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo ERROR: Failed to install dependencies. Check the messages above.
    echo.
    pause
    exit /b 1
)

REM ---------------------------------------------------------------
REM 10/11. Check .env, create from .env.example if missing
REM ---------------------------------------------------------------
if not exist ".env" (
    if exist ".env.example" (
        echo [8/12] No .env file found - creating one from .env.example.
        copy /y ".env.example" ".env" >nul
        echo         Please edit .env and add your AI provider API keys, then re-run this script.
    ) else (
        echo [8/12] WARNING: No .env or .env.example file found. Continuing without one.
    )
) else (
    echo [8/12] .env file found.
)

REM ---------------------------------------------------------------
REM 12/13. Start FastAPI server in its own window
REM ---------------------------------------------------------------
echo [9/12] Starting LeadPilot Nexus server...
start "LeadPilot Nexus Server" cmd /k "cd /d "%~dp0" && "%VENV_PY%" -m uvicorn app:app --host 127.0.0.1 --port 8000 --reload"

REM ---------------------------------------------------------------
REM 14. Wait for /api/health to respond
REM ---------------------------------------------------------------
echo [10/12] Waiting for the server to become healthy...
set HEALTHY=0
for /l %%i in (1,1,30) do (
    curl -s -o nul -w "%%{http_code}" http://localhost:8000/api/health > "%TEMP%\lp_health.txt" 2>nul
    set /p HTTP_CODE=<"%TEMP%\lp_health.txt"
    if "!HTTP_CODE!"=="200" (
        set HEALTHY=1
        goto :health_done
    )
    timeout /t 1 >nul
)
:health_done

if "%HEALTHY%"=="1" (
    echo [11/12] Server is healthy at http://localhost:8000
) else (
    echo [11/12] WARNING: Server did not respond to a health check within 30 seconds.
    echo          It may still be starting - check the server window for errors.
)

REM ---------------------------------------------------------------
REM 15/16. Open Chrome, fall back to default browser
REM ---------------------------------------------------------------
echo [12/12] Opening LeadPilot Nexus in your browser...
set CHROME_PATH=
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set CHROME_PATH=%ProgramFiles%\Google\Chrome\Application\chrome.exe
if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set CHROME_PATH=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe
if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set CHROME_PATH=%LocalAppData%\Google\Chrome\Application\chrome.exe

if defined CHROME_PATH (
    start "" "%CHROME_PATH%" "http://localhost:8000"
) else (
    echo Google Chrome was not found - opening your default browser instead.
    start "" "http://localhost:8000"
)

echo.
echo ============================================================
echo   LeadPilot Nexus is running at http://localhost:8000
echo   API docs available at http://localhost:8000/docs
echo   Close the "LeadPilot Nexus Server" window to stop the app.
echo ============================================================
echo.
pause
