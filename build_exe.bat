@echo off
echo === Auto Blog Headline EXE Builder ===
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo Python is not installed. Please install Python 3.12+
    pause
    exit /b 1
)

REM Install dependencies
echo Installing dependencies...
pip install -e ".[build]"
if errorlevel 1 (
    echo Failed to install dependencies
    pause
    exit /b 1
)

REM Install playwright browsers
echo Installing Playwright browsers...
playwright install chromium
if errorlevel 1 (
    echo Failed to install Playwright browsers
    pause
    exit /b 1
)

REM Build exe
echo.
echo Building executable...
pyinstaller auto_blog_headline.spec --clean

if errorlevel 1 (
    echo Build failed!
    pause
    exit /b 1
)

echo.
echo === Build Complete ===
echo Executable: dist\auto_blog_headline.exe
echo.
echo Note: Copy .env and naver_cookies.json to the same folder as the exe
pause
