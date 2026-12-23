@echo off
cd /d "%~dp0"
py -3.12 -m venv .venv
if not errorlevel 1 goto install
py -3 -m venv .venv
if errorlevel 1 goto failed
:install
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" download_model.py
if errorlevel 1 goto failed
".venv\Scripts\python.exe" download_voice.py
if errorlevel 1 goto failed
".venv\Scripts\python.exe" download_recognition.py
if errorlevel 1 goto failed
".venv\Scripts\python.exe" startup.py on
if errorlevel 1 goto failed
echo.
echo Setup complete. Double-click start.bat to open Nova.
pause
exit /b 0
:failed
echo.
echo Setup failed. Check the message above. Python 3.12 is recommended.
pause
exit /b 1
