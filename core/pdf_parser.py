"""PDF text and layout extraction for IFRS statements."""
import re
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


def _is_numeric_fragment(value):
    value = (value or "").strip().replace("\u00a0", " ")
    if not value:
        return False
    if re.fullmatch(r"[–—-]", value):
        return True
    # Footnote-only fragments are not numeric cells.
    value = re.sub(r"(?i)(?:прим\.?|note)\s*\d+", "", value).strip()
    return bool(re.fullmatch(r"[\(\[]?[-+]?\d[\d\s'’]*(?:[,.]\d+)?[\)\]]?", value))


def extract_visual_rows(pdf_path: str, page_number: int):
    """Return (y, label, cells) rows using adaptive numeric-column detection."""
    with fitz.open(pdf_path) as doc:
        page = doc[page_number - 1]
        fragments = []
        for block in page.get_text("dict").get("blocks", []):
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                value = " ".join(s.get("text", "") for s in spans).strip()
                if not value:
                    continue
                x0, y0, x1, y1 = line.get("bbox", (0, 0, 0, 0))
                fragments.append(((y0 + y1) / 2, x0, value))

        if not fragments:
            return []

        numeric_x = sorted(x for _, x, value in fragments if _is_numeric_fragment(value))
        if numeric_x:
            # First numeric column is the boundary between row labels and values.
            label_boundary = max(120.0, numeric_x[0] - 12.0)
        else:
            label_boundary = page.rect.width * 0.48

    clusters = []
    for y, x, value in sorted(fragments, key=lambda item: item[0]):
        if not clusters or y - clusters[-1]["last_y"] > 4.0:
            clusters.append({"last_y": y, "parts": [(x, value)]})
        else:
            clusters[-1]["last_y"] = y
            clusters[-1]["parts"].append((x, value))

    rows = []
    for cluster in clusters:
        parts = sorted(cluster["parts"], key=lambda item: item[0])
        labels, cells = [], []
        for x, value in parts:
            if x < label_boundary and not _is_numeric_fragment(value):
                labels.append(value)
            elif _is_numeric_fragment(value):
                cells.append(value)
            elif x < label_boundary:
                labels.append(value)
            else:
                # A non-numeric right-side fragment may be a split label or note;
                # preserve it in the source label rather than interpreting it as data.
                labels.append(value)
        label = " ".join(labels).strip()
        if label or cells:
            rows.append((sum_y := 0.0, label, cells))
            rows[-1] = (sum(y for y, _, _ in cluster["parts"]) / len(cluster["parts"]), label, cells)
    return rows


def pdf_needs_ocr(pages, min_chars_per_page=30):
    return [p["page"] for p in pages if len((p.get("text") or "").strip()) < min_chars_per_page]
