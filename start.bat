@echo off
REM Change directory to the script's home folder dynamically (works on any PC)
cd /d "%~dp0"

echo ===================================================
echo   Mobile Storage Analyser - Startup Script
echo ===================================================
echo.

set "VENV_DIR=.venv"
set "USE_UV=0"

REM 1. Check for uv globally
where uv >nul 2>nul
if %ERRORLEVEL% equ 0 (
    set "USE_UV=1"
    echo [+] Found 'uv'. Using it for ultra-fast setup...
) else (
    echo [-] 'uv' not found. Will use standard 'python/pip'.
)

REM 2. Create Virtual Environment
if exist "%VENV_DIR%\Scripts\activate.bat" (
    echo [*] Virtual environment already exists.
) else (
    if "%USE_UV%"=="1" (
        echo [*] Creating virtual environment with uv...
        uv venv
        if %ERRORLEVEL% neq 0 (
            echo [!] WARNING: 'uv venv' failed. Falling back to python venv...
            set "USE_UV=0"
            python -m venv %VENV_DIR%
        )
    ) else (
        echo [*] Creating virtual environment with python -m venv...
        python -m venv %VENV_DIR%
    )
    
    if not exist "%VENV_DIR%\Scripts\activate.bat" (
        echo [!] ERROR: Failed to create virtual environment. Ensure Python is installed.
        goto :error
    )
)

REM 3. Activate Virtual Environment
echo [*] Activating virtual environment...
call "%VENV_DIR%\Scripts\activate.bat"
if %ERRORLEVEL% neq 0 (
    echo [!] ERROR: Failed to activate virtual environment.
    goto :error
)

REM 4. Install Dependencies
if "%USE_UV%"=="1" (
    echo [*] Syncing dependencies using uv...
    uv pip install pandas plotly
    if %ERRORLEVEL% neq 0 (
        echo [!] WARNING: Dependency sync with 'uv' failed. Falling back to standard pip...
        python -m pip install pandas plotly
    )
) else (
    echo [*] Installing dependencies via standard pip...
    python -m pip install pandas plotly
)

if %ERRORLEVEL% neq 0 (
    echo [!] ERROR: Dependency installation failed. Check your internet connection.
    goto :error
)

REM 5. Run Application
echo.
echo [*] Fetching storage details from connected Android device via ADB...
adb shell "du -ak /storage 2>/dev/null || true" > raw_storage.txt
if %ERRORLEVEL% neq 0 (
    echo [!] ERROR: ADB command failed. Please ensure:
    echo     1. Your device is connected via USB.
    echo     2. USB Debugging is enabled in Developer Options.
    echo     3. You have authorized this PC on your device screen.
    goto :error
)

echo [*] Analysing storage data and generating interactive report...
python storage_analyser.py
if %ERRORLEVEL% neq 0 (
    echo [!] ERROR: Execution of storage_analyser.py failed.
    goto :error
) else (
    echo [+] Storage analysis complete!
)

goto :end

:error
echo.
echo [!] An error occurred during execution. Please check the logs above.
echo.

:end
echo Press any key to exit...
pause >nul
