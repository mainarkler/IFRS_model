@echo off
setlocal
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pyinstaller --noconfirm --clean --onefile --windowed --name IFRSAnalyzer  main.py
if errorlevel 1 exit /b 1
echo Build complete: dist\IFRSAnalyzer.exe
