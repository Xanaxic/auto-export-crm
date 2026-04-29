@echo off
REM ===================================================
REM  Chrome CDP 启动脚本（支持多种 Chrome 安装路径）
REM  使用前确保完全关闭所有 Chrome 窗口
REM ===================================================
echo ========================================
echo    Chrome CDP Mode Launcher
echo ========================================
echo.

echo [1/3] Killing all Chrome processes...
taskkill /F /IM chrome.exe >nul 2>&1
timeout /t 2 /nobreak >nul
echo        Done.

echo [2/3] Finding Chrome installation...
set CHROME_PATH=
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    set "CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe"
) else if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
    set "CHROME_PATH=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
) else if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" (
    set "CHROME_PATH=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
)

if "%CHROME_PATH%"=="" (
    echo        [ERROR] Chrome not found. Trying 'chrome' from PATH...
    set "CHROME_PATH=chrome"
) else (
    echo        Found: %CHROME_PATH%
)

echo [3/3] Starting Chrome with debug port 9222...
start "" "%CHROME_PATH%" --remote-debugging-port=9222 --no-first-run --no-default-browser-check
echo        Chrome launched with CDP on port 9222
echo.
echo ========================================
echo    Chrome is ready for CDP mode.
echo    You can now start the scraper.
echo ========================================
echo.
pause
