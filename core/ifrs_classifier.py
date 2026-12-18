"""IFRS statement row classification and period-aware fact extraction.

The extractor is deliberately conservative: it preserves raw values and source
context, and marks facts for review whenever units or period mapping are unclear.
"""
import re
from core.unit_normalizer import detect_unit

METRIC_TERMS = {
    "profit_attributable_parent": [
        "прибыль, относящаяся к собственникам материнской компании",
        "прибыль, относящаяся к акционерам материнской компании",
        "акционеров материнской компании", "акционерам пао",
        "attributable to owners of the parent",
    ],
    "revenue": ["выручка", "revenue", "sales"],
    "cost_of_sales": ["себестоимость продаж", "cost of sales"],
    "gross_profit": ["валовая прибыль", "gross profit"],
    "operating_profit": [
        "прибыль от операционной деятельности", "операционная прибыль", "результаты операционной деятельности",
        "operating profit", "operating income", "ebit",
    ],
    "depreciation_amortization": [
        "амортизация основных средств и нематериальных активов",
        "амортизация основных средств", "амортизация нематериальных активов",
        "амортизация", "depreciation and amortisation",
        "depreciation and amortization", "depreciation",
        "amortisation", "amortization",
    ],
    "finance_costs": ["затраты по финансированию", "финансовые расходы", "finance costs"],
    "profit_before_tax": ["прибыль до налогообложения", "прибыль до налога на прибыль", "profit before tax"],
    "net_income": ["чистая прибыль", "чистый убыток", "profit for the period", "net profit", "net income"],
    "inventories": ["итого запасов", "запасы", "inventories"],
    "current_assets": ["итого оборотных активов", "итого текущие активы", "оборотные активы", "total current assets", "current assets"],
    "current_liabilities": ["итого краткосрочных обязательств", "итого текущие обязательства", "краткосрочные обязательства", "total current liabilities", "current liabilities"],
    "total_assets": ["итого активов", "итого активы", "всего активов", "total assets"],
    "total_equity": ["итого капитала", "итого капитал", "всего капитала", "total equity"],
    "cash": ["денежные средства и их эквиваленты", "cash and cash equivalents"],
    "borrowings_current": ["краткосрочные кредиты и займы", "краткосрочные кредиты", "текущая часть долгосрочных заемных средств", "current borrowings", "short-term borrowings"],
    "borrowings_noncurrent": ["долгосрочные кредиты и займы", "долгосрочные кредиты", "долгосрочные заемные средства", "non-current borrowings", "long-term borrowings"],
    "lease_liabilities": ["обязательства по аренде", "lease liabilities"],
    "nci": ["неконтролирующая доля", "non-controlling interests"],
    "operating_cash_flow": ["чистый поток денежных средств, использованный в операционной деятельности", "чистый поток денежных средств от операционной деятельности", "чистые денежные потоки от операционной деятельности", "чистые денежные потоки использованные в операционной деятельности", "net cash from operating activities", "net cash generated from operating activities"],
    "capex": ["приобретение основных средств", "purchase of property, plant"],
}

FLOW_METRICS = {
    "revenue", "cost_of_sales", "gross_profit", "operating_profit",
    "depreciation_amortization", "finance_costs", "profit_before_tax",
    "net_income", "profit_attributable_parent", "operating_cash_flow", "capex",
}
STOCK_METRICS = {
    "inventories", "cash", "current_assets", "current_liabilities",
    "total_assets", "total_equity", "borrowings_current",
    "borrowings_noncurrent", "lease_liabilities", "nci",
}

_NUM_RE = re.compile(r"(?<![\w])(?:\(?[-+]?\d[\d\s\u00a0'’]*(?:[,.]\d+)?\)?|[–—-])(?![\w])")


def _parse_number(raw):
    s = str(raw or "").strip().replace("\u00a0", "").replace(" ", "")
    if s in {"–", "—", "-"}:
        return None
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("'", "").replace("’", "").replace(",", ".").replace("−", "-")
    try:
        value = float(s)
        return -abs(value) if negative else value
    except (ValueError, TypeError):
        return None


def _statement_kind(text):
    low = (text or "").lower()
    # Restrict the search to the page heading area; notes may mention other statements.
    head = low[:3500]
    if any(x in head for x in (
        "отчет о финансовом положении", "отчёт о финансовом положении",
        "statement of financial position", "баланс"
    )):
        return "balance"
    if any(x in head for x in (
        "отчет о движении денежных средств", "отчёт о движении денежных средств",
        "statement of cash flows", "движение денежных средств"
    )):
        return "cash_flow"
    if any(x in head for x in (
        "отчет о прибылях и убытках", "отчёт о прибылях и убытках",
        "отчет о совокупном доходе", "отчёт о совокупном доходе",
        "отчет о прибыли или убытке", "отчёт о прибыли или убытке",
        "прибыли или убытке и прочем совокупном доходе",
        "statement of profit or loss", "statement of comprehensive income"
    )):
        return "income"
    return "unknown"


def _metric(label, statement_kind=None):
    low = " ".join((label or "").lower().split())
    if not low:
        return None
    exclusions = (
        "влияние изменений курсов валют", "влияние изменения курсов валют",
        "эффект изменения валютных курсов", "курсовая разница",
        "foreign exchange effect", "effect of exchange rate changes",
    )
    if any(x in low for x in exclusions):
        return None
    if "совокупн" in low or "comprehensive" in low:
        return None
    if low.strip(" :.-") in {"прибыль", "прибыль за отчетный период", "profit"}:
        return "net_income"
    # Prefer the longest matching phrase, avoiding generic substring collisions.
    matches = [(len(term), key) for key, terms in METRIC_TERMS.items() for term in terms if term in low]
    if not matches:
        return None
    metric = max(matches)[1]
    if metric == "cash" and statement_kind != "balance":
        return None
    if metric in {"borrowings_current", "borrowings_noncurrent", "lease_liabilities"} and statement_kind not in {"balance", "unknown"}:
        return None
    return metric


def _year_candidates(text):
    return [int(x) for x in re.findall(r"(?<!\d)(20\d{2})(?!\d)", text or "")]


def _periods(text, metric=None, statement_kind=None):
    """Return column periods from statement heading; never infer a period from audit dates."""
    low = (text or "").lower()
    kind = statement_kind or _statement_kind(text)
    is_stock = metric in STOCK_METRICS or kind == "balance"

    # Explicit reporting interval is more reliable than arbitrary years elsewhere on page.
    interval_patterns = [
        (r"(?:за\s*)?(?:шестимесячн\w*\s+период|шесть\s+месяцев|6\s+месяцев|six[- ]month\s+period)", "1П"),
        (r"(?:за\s*)?(?:девятимесячн\w*\s+период|девять\s+месяцев|9\s+месяцев|nine[- ]month\s+period)", "9М"),
        (r"(?:за\s*)?(?:трехмесячн\w*\s+период|трёхмесячн\w*\s+период|три\s+месяца|3\s+месяца|three[- ]month\s+period)", "3М"),
        (r"(?:за\s*)?(?:год(?:овой)?\s+период|год,\s*закончивш\w*|year\s+ended|for\s+the\s+year)", "FY"),
    ]
    years = _year_candidates(text)
    # Prefer years near statement period descriptors and preserve their document order.
    current = years[0] if years else None
    if kind == "balance":
        dates = re.findall(r"(?:на|as at|at)\s+(30\s+июня|31\s+декабря|30\s+june|31\s+december)\s+(20\d{2})", low)
        if dates:
            result = []
            for date, year in dates[:2]:
                d = "30.06" if date.startswith(("30", "30 ")) and ("июня" in date or "june" in date) else "31.12"
                result.append(f"{d}.{year}")
            if len(result) == 1:
                y = int(result[0][-4:])
                result.append(f"31.12.{y-1}")
            return result
    for pattern, prefix in interval_patterns:
        if re.search(pattern, low):
            if current is None:
                break
            if prefix == "FY":
                return [f"FY{current}", f"FY{current-1}"]
            return [f"{prefix} {current}", f"{prefix} {current-1}"]

    # Explicit dates in balance sheets; generic date parsing is not applied to flows.
    date_match = re.search(r"(?:на|as at|at)\s+(30\s+июня|31\s+декабря)\s+(20\d{2})", low)
    if date_match and is_stock:
        dm = "30.06" if date_match.group(1).startswith("30") else "31.12"
        y = int(date_match.group(2))
        return [f"{dm}.{y}", f"31.12.{y-1}"]
    if current and len(set(years)) >= 2:
        if is_stock:
            return [f"31.12.{current}", f"31.12.{current-1}"]
        return [f"FY{current}", f"FY{current-1}"]
    return ["Период не определен", "Сравнительный период не определен"]


def _extract_numeric_cells(cells):
    values = []
    for cell in cells or []:
        # A cell can contain footnote markers; extract the numeric token, not the note number.
        cleaned = re.sub(r"(?i)(?:прим\.?|note)\s*\d+", "", str(cell))
        matches = _NUM_RE.findall(cleaned)
        parsed = [_parse_number(x) for x in matches]
        parsed = [x for x in parsed if x is not None]
        if parsed:
            values.append(parsed[-1])
    return values


def _fact(metric, label, value, period, page, kind, unit, source_text, method):
    multiplier = unit.multiplier
    return {
        "metric": metric, "label_raw": (label or "")[:300], "value": value,
        "period": period, "currency": unit.currency,
        "unit": unit.unit, "multiplier": multiplier,
        "normalized_value": value * multiplier if multiplier is not None else None,
        "page": page, "statement_kind": kind, "source_text": source_text,
        "extraction_method": method,
        "status": "extracted_needs_review" if multiplier is not None else "needs_unit_confirmation",
    }


def find_candidates(pages, pdf_path=None):
    """Extract IFRS facts with statement, period, unit, page and raw-row lineage.

    Text-layer extraction is attempted first. Geometry-based rows are used as the
    primary fallback when a PDF has selectable text but poor reading order. OCR
    remains explicitly marked as lower-confidence evidence.
    """
    results = []
    seen = set()
    document_text = "\n".join(p.get("text", "") for p in pages)
    document_unit = detect_unit(document_text)
    for page in pages:
        text = page.get("text") or ""
        if not text.strip():
            continue
        kind = _statement_kind(text)
        page_unit = detect_unit(text)
        if page_unit.multiplier is None:
            page_unit = document_unit
        if page_unit.currency is None:
            page_unit.currency = document_unit.currency

        rows = []
        # Geometry preserves the visual association between labels and columns.
        if pdf_path:
            try:
                from core.pdf_parser import extract_visual_rows
                rows = extract_visual_rows(pdf_path, page["page"])
            except Exception as exc:
                rows = []
                page["parser_error"] = str(exc)
        if page.get("ocr_used") and page.get("ocr_rows"):
            rows = page["ocr_rows"]

        extraction_method = "ocr_geometry" if page.get("ocr_used") else "pdf_geometry"
        periods = _periods(text, statement_kind=kind)
        for _, label, cells in rows:
            label_low = " ".join((label or "").lower().split())
            metric = _metric(label, kind)
            if metric is None and kind == "balance" and "кредиты и займы" in label_low:
                # In the standard IFRS balance-sheet layout long-term borrowings
                # precede the long-term subtotal, followed by short-term borrowings.
                metric = "borrowings_noncurrent" if generic_borrowings_seen == 0 else "borrowings_current"
                generic_borrowings_seen += 1
            if not metric:
                continue
            values = _extract_numeric_cells(cells)
            if not values:
                continue
            metric_periods = _periods(text, metric, kind)
            for idx, value in enumerate(values[:2]):
                period = metric_periods[idx] if idx < len(metric_periods) else "Период не определен"
                fact = _fact(metric, label, value, period, page["page"], kind,
                             page_unit, label + " | " + " | ".join(cells), extraction_method)
                if page.get("ocr_used"):
                    fact["status"] = "ocr_needs_review"
                key = (metric, period, value, page["page"], label)
                if key not in seen:
                    seen.add(key)
                    results.append(fact)

        # OCR text has no reliable cell geometry. Accept only obvious statement pages
        # and mark every resulting fact for manual validation.
        if page.get("ocr_used") and not page.get("ocr_rows"):
            for line in text.splitlines():
                line = line.strip()
                metric = _metric(line, kind)
                if not metric:
                    continue
                cleaned = re.sub(r"(?i)(?:прим\.?|note)\s*\d+", "", line)
                values = [_parse_number(x) for x in _NUM_RE.findall(cleaned)]
                values = [x for x in values if x is not None]
                metric_periods = _periods(text, metric, kind)
                for idx, value in enumerate(values[:2]):
                    period = metric_periods[idx] if idx < len(metric_periods) else "Период не определен"
                    fact = _fact(metric, line, value, period, page["page"], kind,
                                 page_unit, line, "ocr")
                    fact["status"] = "ocr_needs_review"
                    key = (metric, period, value, page["page"], line)
                    if key not in seen:
                        seen.add(key)
                        results.append(fact)
    return results
