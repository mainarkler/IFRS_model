@echo off
setlocal
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\prepare_tesseract.ps1
if errorlevel 1 exit /b 1
pyinstaller --noconfirm --clean --onefile --windowed --name IFRSAnalyzer --add-data "vendor\tesseract;tesseract" main.py
if errorlevel 1 exit /b 1
echo Build complete: dist\IFRSAnalyzer.exe
