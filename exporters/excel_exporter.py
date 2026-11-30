"""Auditable Excel workbook with source facts, explicit inputs and live formulas."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation


def export_workbook(path, candidates, summary=None, pages=None, input_values=None):
    wb = Workbook()
    inputs = wb.active
    inputs.title = "Inputs"
    inputs.append(["Valuation input", "Value", "Currency", "Source / comment"])
    input_rows = [
        ("Market capitalization", None, None, "Required manual input"),
        ("Financial debt", None, None, "Current + non-current borrowings; exclude leases here"),
        ("Cash and cash equivalents", None, None, "Required; use same currency and unit"),
        ("Non-controlling interests", None, None, "Enter 0 only if confirmed nil"),
        ("Preferred equity", None, None, "Enter 0 only if confirmed nil"),
        ("Lease liabilities", None, None, "Separate IFRS 16 liability"),
        ("Include lease liabilities in EV? (1=yes, 0=no)", 0, None, "Explicit policy switch"),
        ("Net income attributable to parent", None, None, "Use matching period / TTM"),
        ("Estimated selling price", None, None, "IAS 2 NRV input"),
        ("Costs to complete", None, None, "IAS 2 NRV input"),
        ("Costs to sell", None, None, "IAS 2 NRV input"),
        ("Inventory carrying amount", None, None, "IAS 2 comparison input"),
    ]
    for row in input_rows:
        inputs.append(row)
    for row_index, row in enumerate(input_rows, start=2):
        if input_values and row[0] in input_values and input_values[row[0]] is not None:
            inputs.cell(row=row_index, column=2, value=input_values[row[0]])
        if input_values and input_values.get("Currency"):
            inputs.cell(row=row_index, column=3, value=input_values["Currency"])

    val = wb.create_sheet("Valuation")
    val.append(["Metric", "Calculated value", "Formula / condition"])
    val.append(["Enterprise Value", '=IF(OR(Inputs!B2="",Inputs!B3="",Inputs!B4="",Inputs!B5="",Inputs!B6="",AND(Inputs!B8=1,Inputs!B7="")),"",Inputs!B2+Inputs!B3+Inputs!B5+Inputs!B6-Inputs!B4+IF(Inputs!B8=1,Inputs!B7,0))',
                 "Market cap + debt + NCI + preferred equity - cash; leases included only when switch=1"])
    val.append(["P/E", '=IF(OR(Inputs!B2="",Inputs!B9="",Inputs!B9<=0),"",Inputs!B2/Inputs!B9)',
                 "Not calculated for missing or non-positive attributable earnings"])
    val.append(["Net realizable value", '=IF(OR(Inputs!B10="",Inputs!B11="",Inputs!B12=""),"",Inputs!B10-Inputs!B11-Inputs!B12)',
                 "IAS 2: selling price less costs to complete and sell"])
    val.append(["Inventory write-down", '=IF(OR(B4="",Inputs!B13=""),"",MAX(Inputs!B13-B4,0))',
                 "MAX(carrying amount - NRV, 0)"])
    val.append(["Completeness", '=IF(OR(Inputs!B2="",Inputs!B3="",Inputs!B4="",Inputs!B5="",Inputs!B6=""),"INCOMPLETE","INPUTS PROVIDED")',
                 "Blank inputs are not treated as zero"])

    facts = wb.create_sheet("Extracted Data")
    facts.append(["Metric", "Raw label", "Value (source unit)", "Period", "Currency", "Source unit",
                  "Multiplier", "Normalized value", "PDF page", "Source text", "Status"])
    for item in candidates:
        facts.append([item.get("metric"), item.get("label_raw"), item.get("value"), item.get("period"),
                      item.get("currency"), item.get("unit"), item.get("multiplier"),
                      item.get("normalized_value"), item.get("page"), item.get("source_text"),
                      item.get("status")])

    norm = wb.create_sheet("Units & Normalization")
    norm.append(["Rule", "Value"])
    norm.append(["Canonical storage", "Base unit of source currency"])
    norm.append(["Thousand", "× 1,000"])
    norm.append(["Million", "× 1,000,000"])
    norm.append(["Billion", "× 1,000,000,000"])
    norm.append(["Unknown unit", "No automatic normalization; manual confirmation required"])
    norm.append(["Currency conversion", "Not performed; all valuation inputs must share one currency"])

    checks = wb.create_sheet("Checks")
    checks.append(["Check", "Status", "Comment"])
    checks.append(["Extraction", "Review required" if candidates else "No rows", f"{len(candidates)} candidate facts"])
    image_pages = [p["page"] for p in (pages or []) if p.get("is_image_only")]
    checks.append(["OCR", "Incomplete" if image_pages else "Processed / no image-only pages",
                   "Pages requiring OCR/manual review: " + ", ".join(map(str, image_pages))])
    checks.append(["Valuation", "Formula-driven", "Blank inputs remain blank; review source currency, period and scale"])
    checks.append(["IFRS review", "Required", "Automated extraction is a candidate, not an accounting conclusion"])

    header_fill = PatternFill("solid", fgColor="24415F")
    for sheet in wb.worksheets:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
        for col in sheet.columns:
            width = min(max(len(str(cell.value or "")) for cell in col) + 2, 55)
            sheet.column_dimensions[get_column_letter(col[0].column)].width = max(13, width)
        for row in sheet.iter_rows():
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    inputs["B8"].number_format = "0"
    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.calculation.calcMode = "auto"
    wb.save(path)
    return path
