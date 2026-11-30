from pathlib import Path
APP_NAME = "IFRS Analyzer"
APP_VERSION = "0.3.0-desktop"
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "reports"
OUTPUT_DIR = DATA_DIR / "exports"
for folder in (UPLOAD_DIR, OUTPUT_DIR):
    folder.mkdir(parents=True, exist_ok=True)
