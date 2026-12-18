"""Smoke test for the bundled Tesseract executable and language data."""
from PIL import Image, ImageDraw, ImageFont

from core.ocr import image_to_text


def main():
    image = Image.new("RGB", (900, 180), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 45), "IFRS ANALYZER 2026", fill="black", font=ImageFont.load_default(size=48))
    text = image_to_text(image, languages="eng", config="--psm 7")
    print("Tesseract smoke-test output:", repr(text))
    if "IFRS" not in text.upper():
        raise SystemExit("Tesseract OCR smoke test failed: expected text was not recognized")


if __name__ == "__main__":
    main()
