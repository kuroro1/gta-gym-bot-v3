@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -m pip install -r requirements.txt
if errorlevel 1 goto error
py -m PyInstaller --noconfirm --clean --onefile --name gym_bot_v3 --collect-all dxcam gym_bot_v3.py
if errorlevel 1 goto error
echo Built: dist\gym_bot_v3.exe
pause
exit /b 0
:error
echo Build failed
pause
exit /b 1
