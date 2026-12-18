"""Locate the bundled or locally installed Tesseract OCR engine."""
import os
import shutil
import sys
from pathlib import Path


def _candidate_roots():
    roots = []
    if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        roots.append(Path(sys._MEIPASS) / "tesseract")
    project_root = Path(__file__).resolve().parents[1]
    roots.append(project_root / "vendor" / "tesseract")

    configured = os.environ.get("TESSERACT_CMD")
    if configured:
        roots.append(Path(configured).expanduser().resolve().parent)

    found = shutil.which("tesseract")
    if found:
        roots.append(Path(found).resolve().parent)

    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if base:
            roots.append(Path(base) / "Tesseract-OCR")
    return roots


def configure_tesseract():
    """Configure pytesseract and return (executable, tessdata_dir)."""
    import pytesseract

    for root in _candidate_roots():
        executable = root / "tesseract.exe"
        if not executable.is_file():
            executable = root / "tesseract"
        tessdata = root / "tessdata"
        if executable.is_file() and tessdata.is_dir():
            pytesseract.pytesseract.tesseract_cmd = str(executable)
            # Tesseract's dependent DLLs are shipped beside the executable.
            if hasattr(os, "add_dll_directory") and os.name == "nt":
                try:
                    os.add_dll_directory(str(root))
                except OSError:
                    pass
            os.environ["PATH"] = str(root) + os.pathsep + os.environ.get("PATH", "")
            return executable, tessdata

    raise RuntimeError(
        "Tesseract OCR не найден. Используйте сборку IFRS Analyzer со встроенным OCR "
        "или установите Tesseract 5 и языковые данные rus+eng."
    )


def available_languages():
    try:
        executable, tessdata = configure_tesseract()
        import subprocess
        result = subprocess.run(
            [str(executable), "--list-langs", "--tessdata-dir", str(tessdata)],
            capture_output=True, text=True, timeout=15, check=False,
        )
        return sorted(
            line.strip() for line in (result.stdout or "").splitlines()
            if line.strip() and not line.lower().startswith("list of")
        )
    except Exception:
        return []
