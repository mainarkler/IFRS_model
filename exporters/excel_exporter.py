from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


def export_workbook(path, candidates, summary=None, pages=None):
    wb = Workbook()
    ws = wb.active
    ws.title = "Valuation"
    ws.append(["IFRS Analyzer — Valuation"])
    ws["A1"].font = Font(bold=True, size=16)
    ws.append(["Metric", "Value", "Currency", "Formula / note"])
    for row in (summary or []):
        ws.append(row)

    facts = wb.create_sheet("Extracted Data")
    headers = ["Metric", "Raw label", "Value (source unit)", "Period", "Currency", "Source unit", "Multiplier", "Normalized value", "PDF page", "Source text", "Status"]
    facts.append(headers)
    for c in facts[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="24415F")
    for item in candidates:
        facts.append([item.get("metric"), item.get("label_raw"), item.get("value"), item.get("period"),
                      item.get("currency"), item.get("unit"), item.get("multiplier"),
                      item.get("normalized_value"), item.get("page"), item.get("source_text"), item.get("status")])

    norm = wb.create_sheet("Units & Normalization")
    norm.append(["Rule", "Value"])
    norm.append(["Canonical storage", "Base unit of the source currency"])
    norm.append(["Thousand", "× 1,000"])
    norm.append(["Million", "× 1,000,000"])
    norm.append(["Billion", "× 1,000,000,000"])
    norm.append(["Unknown unit", "Do not normalize automatically; manual review required"])
    norm.append(["Report scale", "Unit is detected from page/table context; confirm before using valuation inputs"])

    checks = wb.create_sheet("Checks")
    checks.append(["Check", "Status", "Comment"])
    checks.append(["Extraction", "Rows extracted" if candidates else "No rows", f"{len(candidates)} labelled numeric facts; all require review"])
    checks.append(["Unit detection", "Review required", "Source statements specify scale in table headers; verify the detected unit before valuation"])
    image_pages = [p["page"] for p in (pages or []) if p.get("is_image_only")]
    checks.append(["OCR", "Not run" if image_pages else "No image-only pages detected", "Pages requiring OCR/manual review: " + ", ".join(map(str, image_pages))])
    checks.append(["Valuation completeness", "Incomplete", "Market capitalization and debt inputs are not inferred from missing/image-only data"])

    for sheet in wb.worksheets:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for col in sheet.columns:
            width = min(max(len(str(cell.value or "")) for cell in col) + 2, 55)
            sheet.column_dimensions[get_column_letter(col[0].column)].width = max(13, width)
        for row in sheet.iter_rows():
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    wb.save(path)
    return path
