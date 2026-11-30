"""PDF text, geometry and optional local OCR extraction."""
import fitz


def extract_pdf_pages(pdf_path: str, ocr: bool = False, languages: str = "rus+eng", dpi: int = 250):
    pages = []
    with fitz.open(pdf_path) as doc:
        for index, page in enumerate(doc):
            text = page.get_text("text") or ""
            ocr_used = False
            ocr_error = None
            if ocr and len(text.strip()) < 30:
                try:
                    from core.ocr import image_to_text
                    pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
                    import io
                    from PIL import Image
                    image = Image.open(io.BytesIO(pix.tobytes("png")))
                    recognized = image_to_text(image, languages=languages)
                    if recognized.strip():
                        text = recognized
                        ocr_used = True
                except Exception as exc:
                    ocr_error = str(exc)
            pages.append({
                "page": index + 1, "text": text, "width": float(page.rect.width),
                "height": float(page.rect.height), "is_image_only": len(text.strip()) < 30,
                "ocr_used": ocr_used, "ocr_error": ocr_error,
            })
    return pages


def extract_visual_rows(pdf_path: str, page_number: int):
    """Reconstruct table-like rows using PDF text geometry (not OCR)."""
    rows = []
    with fitz.open(pdf_path) as doc:
        page = doc[page_number - 1]
        grouped = {}
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                text = " ".join(s.get("text", "") for s in spans).strip()
                if not text:
                    continue
                x0, y0, x1, y1 = line.get("bbox", (0, 0, 0, 0))
                grouped.setdefault(round((y0 + y1) / 2, 1), []).append((x0, text))
        for y in sorted(grouped):
            parts = sorted(grouped[y], key=lambda z: z[0])
            labels, nums = [], []
            for x, text in parts:
                if x < 330:
                    labels.append(text)
                elif x >= 380 and (any(ch.isdigit() for ch in text) or text.strip() in {"–", "-"}):
                    nums.append(text)
            if labels or nums:
                rows.append((y, " ".join(labels).strip(), nums))
    return rows


def pdf_needs_ocr(pages, min_chars_per_page=30):
    return [p["page"] for p in pages if len((p.get("text") or "").strip()) < min_chars_per_page]
