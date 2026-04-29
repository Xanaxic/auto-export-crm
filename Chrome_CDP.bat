@echo off
REM ===================================================
REM  Chrome CDP Launcher - Uses YOUR real Chrome profile
REM  Login to Instagram FIRST, then start the scraper
REM ===================================================
echo ========================================
echo    Chrome CDP Mode - Real Profile
echo ========================================
echo.
echo This will restart Chrome with debug port 9222.
echo Your extensions, bookmarks, and logins will be preserved.
echo.
echo IMPORTANT: After Chrome opens, manually go to Instagram
echo and log in. Then start the scraper software.
echo.

:kill_loop
echo Step 1: Close Chrome...
taskkill /F /IM chrome.exe >nul 2>&1
ping 127.0.0.1 -n 3 >nul

tasklist /FI "IMAGENAME eq chrome.exe" 2>nul | find "chrome.exe" >nul
if not %ERRORLEVEL% EQU 0 goto start_chrome
echo        Chrome still running! Close all windows (check system tray).
pause
goto kill_loop

:start_chrome
echo Step 2: Find Chrome...
set "CHROME="
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    set "CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"
) else if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
    set "CHROME=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
) else if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" (
    set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
)

if "%CHROME%"=="" (
    echo        FAIL: Chrome not found.
    pause
    exit /b 1
)
echo        Found: %CHROME%

echo Step 3: Launch Chrome (YOUR profile, debug port 9222)...
start "" "%CHROME%" --remote-debugging-port=9222 --remote-allow-origins=*

echo.
echo ========================================
echo    Chrome launched with YOUR profile.
echo.
echo    Next steps:
echo    1. In Chrome, go to instagram.com
echo    2. Log in to your Instagram account
echo    3. Then start the scraper software
echo ========================================
pause
