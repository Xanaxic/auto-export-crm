@echo off
REM ===================================================
REM  Chrome CDP 启动脚本 v2 — 带诊断
REM ===================================================
echo ========================================
echo    Chrome CDP Mode Launcher v2
echo ========================================
echo.

:kill_chrome
echo [1/4] Killing all Chrome processes...
taskkill /F /IM chrome.exe 2>&1
echo        Waiting 5 seconds for processes to die...
timeout /t 5 /nobreak >nul

REM Verify Chrome is really dead
tasklist /FI "IMAGENAME eq chrome.exe" /FO CSV /NH 2>nul | findstr /I "chrome" >nul
if %errorlevel% equ 0 (
    echo        ERROR: Chrome processes still alive!
    echo        Please manually close ALL Chrome windows (including tray icon)
    echo        Then press any key to retry...
    pause >nul
    goto kill_chrome
)
echo        All Chrome processes killed.

echo.
echo [2/4] Finding Chrome...
set "CHROME_PATH="
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    set "CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe"
    echo        Found 64-bit: %CHROME_PATH%
)
if not defined CHROME_PATH if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
    set "CHROME_PATH=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    echo        Found 32-bit: %CHROME_PATH%
)
if not defined CHROME_PATH if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" (
    set "CHROME_PATH=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
    echo        Found in LocalAppData: %CHROME_PATH%
)
if not defined CHROME_PATH (
    echo        Chrome not found in standard paths.
    echo        Locating via registry...
    for /f "tokens=2*" %%a in ('reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe" /ve 2^>nul') do set "CHROME_PATH=%%b"
    if defined CHROME_PATH (
        echo        Found via registry: %CHROME_PATH%
        for /f "tokens=1" %%a in ("%CHROME_PATH%") do set "CHROME_PATH=%%a"
    ) else (
        echo        ERROR: Cannot find Chrome.
        pause
        exit /b 1
    )
)

echo.
echo [3/4] Launching Chrome with debug port 9222...
echo        Command: "%CHROME_PATH%" --remote-debugging-port=9222 --no-first-run
start "ChromeCDP" "%CHROME_PATH%" --remote-debugging-port=9222 --no-first-run --no-default-browser-check --new-window about:blank

echo        Waiting 5 seconds for Chrome to start...
timeout /t 5 /nobreak >nul

echo.
echo [4/4] Verifying CDP port 9222...
powershell -Command "$tcp = Get-NetTCPConnection -LocalPort 9222 -ErrorAction SilentlyContinue; if ($tcp) { Write-Host '        [OK] Port 9222 is LISTENING' } else { Write-Host '        [FAIL] Port 9222 is NOT open' }; exit 0" 2>nul

netstat -ano | findstr ":9222" | findstr "LISTENING" >nul
if %errorlevel% equ 0 (
    echo        [OK] Port 9222 verified via netstat
) else (
    echo        [FAIL] Port 9222 NOT listening (netstat check)
)

echo.
echo ========================================
echo    If port 9222 is shown as LISTENING:
echo    Run: venv\Scripts\python test_cdp_diagnostics.py
echo.
echo    If NOT listening - try this:
echo    1. Close ALL Chrome windows
echo    2. Open CMD as Administrator
echo    3. Paste this exact command:
echo       "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --new-window about:blank
echo ========================================
pause
