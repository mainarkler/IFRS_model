"""PDF text and layout extraction for IFRS statements.

Rows are reconstructed from visual text positions. Footnote/reference columns are
excluded from financial values; wrapped labels are joined to their numeric row.
"""
import re
import fitz


_NUMERIC = re.compile(r"[\(\[]?[-+]?\d[\d\s'’]*(?:[,.]\d+)?[\)\]]?")


def extract_pdf_pages(pdf_path: str, ocr: bool = False, languages: str = "rus+eng", dpi: int = 300):
    pages = []
    with fitz.open(pdf_path) as doc:
        for index, page in enumerate(doc):
            text = page.get_text("text") or ""
            ocr_used = False
            ocr_error = None
            ocr_rows = []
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
                        ocr_rows = extract_ocr_rows(image, languages=languages)
                    else:
                        ocr_rows = []
                        ocr_error = "OCR не распознал текст на странице"
                except Exception as exc:
                    ocr_error = str(exc)
            pages.append({
                "page": index + 1, "text": text, "width": float(page.rect.width),
                "height": float(page.rect.height), "is_image_only": len(text.strip()) < 30,
                "ocr_used": ocr_used, "ocr_error": ocr_error, "ocr_rows": ocr_rows,
            })
    return pages


def _is_numeric_fragment(value):
    value = (value or "").strip().replace("\u00a0", " ")
    if not value:
        return False
    if value in {"–", "—", "-"}:
        return True
    value = re.sub(r"(?i)(?:прим\.?|note)\s*\d+", "", value).strip()
    return bool(_NUMERIC.fullmatch(value))


def _numeric_columns(fragments):
    """Find aligned numeric columns and discard the leftmost note/reference column."""
    xs = sorted(x for _, x, value in fragments if _is_numeric_fragment(value))
    if not xs:
        return None
    clusters = []
    for x in xs:
        if not clusters or x - clusters[-1][-1] > 28:
            clusters.append([x])
        else:
            clusters[-1].append(x)
    centers = [sum(group) / len(group) for group in clusters if len(group) >= 2]
    if len(centers) >= 3:
        # IFRS statement pages commonly have a note column followed by two value columns.
        return centers[-2] - 18
    if len(centers) == 2:
        return centers[0] - 18
    return None


def extract_visual_rows(pdf_path: str, page_number: int):
    """Return (y, label, cells); values are ordered left-to-right, note refs excluded."""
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
        value_boundary = _numeric_columns(fragments)

    clusters = []
    for y, x, value in sorted(fragments, key=lambda item: item[0]):
        if not clusters or y - clusters[-1]["last_y"] > 4.5:
            clusters.append({"last_y": y, "parts": [(x, value)]})
        else:
            clusters[-1]["last_y"] = y
            clusters[-1]["parts"].append((x, value))

    raw_rows = []
    for cluster in clusters:
        labels, cells = [], []
        for x, value in sorted(cluster["parts"], key=lambda item: item[0]):
            if _is_numeric_fragment(value):
                if value_boundary is None or x >= value_boundary:
                    cells.append(value)
            else:
                labels.append(value)
        raw_rows.append([cluster["last_y"],
                         " ".join(labels).strip(), cells])

    # Join wrapped labels and value fragments. This also handles table labels whose
    # last word is on the baseline immediately above/below the numeric cells.
    rows, pending_labels = [], []
    for y, label, cells in raw_rows:
        if label and not cells:
            # Lowercase fragments are usually the continuation of the previous row label
            # (e.g. "участки", "покупателями", "нематериальных активов").
            if rows and label[:1].islower() and y - rows[-1][0] <= 36:
                rows[-1][1] = (rows[-1][1] + " " + label).strip()
            else:
                pending_labels.append((y, label))
            continue
        if cells:
            nearby = [s for py, s in pending_labels if abs(y - py) <= 16]
            label = " ".join(nearby + ([label] if label else [])).strip()
            pending_labels = [(py, s) for py, s in pending_labels if abs(y - py) > 16]
            if not label and rows and y - rows[-1][0] <= 12:
                rows[-1][2].extend(cells)
            elif label:
                rows.append([y, label, cells])
        elif label:
            rows.append([y, label, []])

    return [(y, label, cells) for y, label, cells in rows if label and cells]


def extract_ocr_rows(image, languages="rus+eng"):
    """Read scanned statement tables with OCR word coordinates, not plain text lines."""
    try:
        import pytesseract
        from pytesseract import Output
        from core.tesseract_runtime import configure_tesseract
        _, tessdata = configure_tesseract()
    except Exception as exc:
        raise RuntimeError(f"Не удалось инициализировать Tesseract OCR: {exc}") from exc

    data = pytesseract.image_to_data(
        image, lang=languages,
        config=f'--psm 6 --tessdata-dir "{tessdata}"',
        output_type=Output.DICT
    )
    lines = {}
    numeric_groups = []
    for i, raw in enumerate(data.get("text", [])):
        token = (raw or "").strip()
        if not token:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        x0 = int(data["left"][i])
        x1 = x0 + int(data["width"][i])
        lines.setdefault(key, []).append((x0, x1, token))

    prepared = []
    for words in lines.values():
        words.sort(key=lambda item: item[0])
        groups, labels = [], []
        for x0, x1, token in words:
            numeric = bool(re.fullmatch(r"[(){}0-9,.'’–—-]+", token))
            if numeric:
                if groups and x0 - groups[-1][-1][1] <= 16:
                    groups[-1].append((x0, x1, token))
                else:
                    groups.append([(x0, x1, token)])
            else:
                labels.append((x0, token))
        for group in groups:
            numeric_groups.append(sum(item[0] for item in group) / len(group))
        prepared.append((groups, labels))

    # Frequent right-side alignments are the financial value columns. Isolated
    # numbers in the note column, page number, and footnote markers are excluded.
    clusters = []
    for x in sorted(numeric_groups):
        if not clusters or x - clusters[-1][-1] > 45:
            clusters.append([x])
        else:
            clusters[-1].append(x)
    centers = [sum(group) / len(group) for group in clusters if len(group) >= 5]
    value_centers = centers[-2:] if len(centers) >= 2 else centers
    if not value_centers:
        return []
    label_boundary = value_centers[0] - 35

    raw_rows = []
    for groups, labels in prepared:
        cells = []
        for group in groups:
            center = sum(item[0] for item in group) / len(group)
            if min(abs(center - column) for column in value_centers) <= 85:
                cells.append(" ".join(item[2] for item in group))
        label = " ".join(token for x, token in sorted(labels) if x < label_boundary)
        if label or cells:
            raw_rows.append([0.0, label.strip(), cells])

    # Join wrapped lowercase labels to the preceding row; uppercase new labels
    # are held for the following numeric row.
    rows, pending = [], []
    for _, label, cells in raw_rows:
        if label and not cells:
            if rows and label[:1].islower():
                rows[-1][1] = (rows[-1][1] + " " + label).strip()
            else:
                pending.append(label)
            continue
        if cells:
            label = " ".join(pending + ([label] if label else [])).strip()
            pending = []
            if label:
                rows.append([0.0, label, cells])
    return [(y, label, cells) for y, label, cells in rows if label and cells]

def pdf_needs_ocr(pages, min_chars_per_page=30):
    return [p["page"] for p in pages if len((p.get("text") or "").strip()) < min_chars_per_page]
