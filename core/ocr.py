"""Local Tesseract OCR integration; supports bundled Windows runtime."""
from pathlib import Path

from core.tesseract_runtime import configure_tesseract


class OCRUnavailable(RuntimeError):
    pass


def image_to_text(image, languages="rus+eng", config="--psm 6"):
    try:
        import pytesseract
        from PIL import Image
        _, tessdata = configure_tesseract()
    except Exception as exc:
        raise OCRUnavailable(str(exc)) from exc

    if isinstance(image, (str, Path)):
        image = Image.open(image)
    try:
        tessdata_arg = f'--tessdata-dir "{tessdata}"'
        return pytesseract.image_to_string(
            image, lang=languages, config=f"{config} {tessdata_arg}"
        )
    except Exception as exc:
        raise OCRUnavailable(
            f"Tesseract OCR не смог распознать страницу ({exc}). "
            "Проверьте наличие языковых файлов rus.traineddata и eng.traineddata."
        ) from exc
