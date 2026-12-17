@echo off
setlocal
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pyinstaller --noconfirm --clean --onefile --windowed --name IFRSAnalyzer --collect-all PySide6 --collect-all fitz main.py
if errorlevel 1 exit /b 1
echo Build complete: dist\IFRSAnalyzer.exe
