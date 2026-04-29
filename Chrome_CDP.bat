@echo off
chcp 65001 >nul 2>&1
echo ========================================
echo    Chrome CDP Launcher v4 - Force New Instance
echo ========================================
echo.

:kill_loop
echo Step 1: Force-close ALL Chrome processes...
taskkill /F /IM chrome.exe >nul 2>&1
echo Waiting 3 seconds...
ping 127.0.0.1 -n 4 >nul

echo Step 2: Verify Chrome is dead...
tasklist /FI "IMAGENAME eq chrome.exe" 2>nul | find "chrome.exe" >nul
if not %ERRORLEVEL% EQU 0 goto start_chrome
echo        Chrome still running!
echo        Open Task Manager (Ctrl+Shift+Esc), find all chrome.exe, End Task.
echo        Then press any key to retry...
pause >nul
goto kill_loop

:start_chrome
echo        OK: Chrome is fully closed.
echo.
echo Step 3: Launch Chrome with CDP (FORCED new instance)...
set "CDP_PROFILE=%TEMP%\chrome_cdp_profile"
echo        Profile dir: %CDP_PROFILE%

if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    set "CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"
) else if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
    set "CHROME=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
) else (
    echo        FAIL: Chrome not found.
    pause
    exit /b 1
)

echo        Command: "%CHROME%" --remote-debugging-port=9222 --user-data-dir="%CDP_PROFILE%" --new-window about:blank
start "" "%CHROME%" --remote-debugging-port=9222 --remote-allow-origins=* --user-data-dir="%CDP_PROFILE%" --new-window about:blank

echo        Waiting for Chrome to start...
ping 127.0.0.1 -n 8 >nul

echo.
echo Step 4: Verify port 9222...
netstat -ano 2>nul | find ":9222" | find "LISTENING" >nul
if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================
    echo    SUCCESS - Port 9222 is LISTENING!
    echo    Now run in same CMD window:
    echo      venv\Scripts\python test_cdp_diagnostics.py
    echo ========================================
) else (
    echo.
    echo ========================================
    echo    FAIL - Port 9222 still not open.
    echo.
    echo    LAST RESORT - copy this EXACT line into CMD:
    echo    "%CHROME%" --remote-debugging-port=9222 --remote-allow-origins=* --user-data-dir="%TEMP%\chrome_cdp" --new-window about:blank
    echo ========================================
)
pause
