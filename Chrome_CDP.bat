@echo off
echo Killing all Chrome processes...
taskkill /F /IM chrome.exe >nul 2>&1
timeout /t 2 /nobreak >nul
echo Starting Chrome with debug port 9222...
start "" chrome --remote-debugging-port=9222
echo.
echo Done. You can now run the scraper.
pause
