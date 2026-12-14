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
    """Reconstruct table rows from PDF text geometry.

    PDF generators often place a row label and numeric cells on baselines
    that differ by 1-3 points. Cluster nearby lines before classifying columns.
    """
    import re
    with fitz.open(pdf_path) as doc:
        page = doc[page_number - 1]
        fragments = []
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                text = " ".join(s.get("text", "") for s in spans).strip()
                if not text:
                    continue
                x0, y0, x1, y1 = line.get("bbox", (0, 0, 0, 0))
                fragments.append(((y0 + y1) / 2, x0, text))

    clusters = []
    for y, x, text in sorted(fragments, key=lambda item: item[0]):
        if not clusters or y - clusters[-1]["last_y"] > 4.5:
            clusters.append({"ys": [y], "last_y": y, "parts": [(x, text)]})
        else:
            clusters[-1]["ys"].append(y)
            clusters[-1]["last_y"] = y
            clusters[-1]["parts"].append((x, text))

    rows = []
    for cluster in clusters:
        parts = sorted(cluster["parts"], key=lambda item: item[0])
        labels, nums = [], []
        for x, text in parts:
            if x < 330:
                labels.append(text)
            elif re.search(r"\d", text) or text.strip() in {"–", "-"}:
                nums.append(text)
        if labels or nums:
            rows.append((sum(cluster["ys"]) / len(cluster["ys"]),
                         " ".join(labels).strip(), nums))
    return rows

def pdf_needs_ocr(pages, min_chars_per_page=30):
    return [p["page"] for p in pages if len((p.get("text") or "").strip()) < min_chars_per_page]
