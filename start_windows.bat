@echo off
rem Start TalentLens on Windows: double-click this file.
rem The first start creates a private Python environment in the .venv folder and
rem installs what the app needs; this takes a few minutes. Later starts are quick.
setlocal
cd /d "%~dp0"

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=python"
if not defined PY (
    echo TalentLens needs Python 3.10 or newer: https://www.python.org/downloads/
    echo When installing, tick "Add python.exe to PATH". Then start this file again.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating the Python environment ^(first start only^)...
    %PY% -m venv .venv || goto failed
)
fc /b requirements.txt ".venv\requirements.installed" >nul 2>nul
if errorlevel 1 (
    echo Installing what the app needs ^(first start only, a few minutes^)...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade pip || goto failed
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
    copy /y requirements.txt ".venv\requirements.installed" >nul
)

echo.
echo TalentLens is starting at http://localhost:8501
echo Keep this window open while you use it. To stop: close it or press Ctrl+C.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py
pause
exit /b 0

:failed
echo.
echo Something went wrong: see the messages above.
pause
exit /b 1
