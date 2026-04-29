@echo off
chcp 65001 >nul 2>&1
echo ========================================
echo    Chrome CDP Mode Launcher v3
echo ========================================
echo.

:kill_loop
echo Step 1: Close Chrome...
taskkill /F /IM chrome.exe >nul 2>&1
echo Waiting 3 seconds...
ping 127.0.0.1 -n 4 >nul

echo Step 2: Check Chrome status...
tasklist /FI "IMAGENAME eq chrome.exe" 2>nul | find "chrome.exe" >nul
if not %ERRORLEVEL% EQU 0 goto start_chrome

echo        Chrome still running!
echo        Close ALL Chrome windows manually (check system tray too).
echo        Then press any key to retry...
pause >nul
goto kill_loop

:start_chrome
echo        OK: Chrome is closed.
echo.
echo Step 3: Start Chrome with debug port on 9222...
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --new-window about:blank
) else if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
    start "" "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --new-window about:blank
) else (
    echo        FAIL: Chrome not found.
    echo        Expected at: C:\Program Files\Google\Chrome\Application\chrome.exe
    pause
    exit /b 1
)

echo        Waiting for Chrome to start...
ping 127.0.0.1 -n 6 >nul

echo.
echo Step 4: Verify port 9222...
netstat -ano 2>nul | find ":9222" | find "LISTENING" >nul
if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================
    echo    SUCCESS - Port 9222 is open!
    echo    Now run:
    echo      venv\Scripts\python test_cdp_diagnostics.py
    echo ========================================
) else (
    echo.
    echo ========================================
    echo    FAIL - Port 9222 not open.
    echo.
    echo    MANUAL FIX:
    echo    Copy and paste this EXACT command in CMD:
    echo      "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
    echo ========================================
)
pause
