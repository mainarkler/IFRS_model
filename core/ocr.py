"""Optional local Tesseract OCR. No network or cloud service is used."""
from pathlib import Path


class OCRUnavailable(RuntimeError):
    pass


def image_to_text(image, languages="rus+eng", config="--psm 6"):
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise OCRUnavailable("Install pytesseract and Pillow to enable OCR") from exc
    if isinstance(image, (str, Path)):
        image = Image.open(image)
    try:
        return pytesseract.image_to_string(image, lang=languages, config=config)
    except Exception as exc:
        raise OCRUnavailable(
            "Tesseract OCR failed. Install the Tesseract executable and Russian/English language packs."
        ) from exc
