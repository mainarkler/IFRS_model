import re
from core.unit_normalizer import detect_unit

METRIC_TERMS = {
    "profit_attributable_parent": ["акционеров материнской компании", "акционерам пао", "прибыль, относящаяся к собственникам", "attributable to owners of the parent"],
    "revenue": ["выручка", "revenue", "sales"],
    "cost_of_sales": ["себестоимость продаж", "cost of sales"],
    "gross_profit": ["валовая прибыль", "gross profit"],
    "operating_profit": ["прибыль от операционной деятельности", "операционная прибыль", "operating profit", "ebit"],
    "depreciation_amortization": ["амортизация основных средств и нематериальных активов", "амортизация", "depreciation and amortisation", "depreciation and amortization", "depreciation", "amortisation", "amortization"],
    "finance_costs": ["затраты по финансированию", "finance costs"],
    "profit_before_tax": ["прибыль до налогообложения", "прибыль до налога на прибыль", "profit before tax"],
    "net_income": ["чистая прибыль", "чистый убыток", "profit for the period", "net profit", "net income"],
    "inventories": ["итого запасов", "запасы", "inventories"],
    "current_assets": ["итого оборотных активов", "итого текущие активы", "оборотные активы", "total current assets", "current assets"],
    "current_liabilities": ["итого краткосрочных обязательств", "итого текущие обязательства", "краткосрочные обязательства", "total current liabilities", "current liabilities"],
    "total_assets": ["итого активов", "итого активы", "всего активов", "total assets"],
    "total_equity": ["итого капитала", "итого капитал", "всего капитала", "total equity"],
    "cash": ["итого денежные средства и их эквиваленты", "денежные средства и их эквиваленты на конец года", "денежные средства и их эквиваленты", "cash and cash equivalents"],
    "borrowings_current": ["краткосрочные кредиты и займы", "краткосрочные кредиты", "текущая часть долгосрочных заемных средств", "current borrowings", "short-term borrowings"],
    "borrowings_noncurrent": ["долгосрочные кредиты и займы", "долгосрочные кредиты", "долгосрочные заемные средства", "non-current borrowings", "long-term borrowings"],
    "lease_liabilities": ["обязательства по аренде", "lease liabilities"],
    "nci": ["неконтролирующая доля", "non-controlling interests"],
    "operating_cash_flow": ["чистые денежные потоки использованные в операционной деятельности", "net cash from operating activities"],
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


def _parse_number(raw):
    s = raw.strip().replace("\\u00a0", "").replace(" ", "")
    if s in {"–", "-"}:
        return None
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("'", "").replace("’", "").replace(",", ".").replace("−", "-")
    try:
        value = float(s)
        return -value if negative else value
    except ValueError:
        return None


def _statement_kind(text):
    low = (text or "").lower()
    if any(x in low[:1800] for x in (
        "отчет о финансовом положении", "отчёт о финансовом положении",
        "statement of financial position", "баланс"
    )):
        return "balance"
    if any(x in low[:1800] for x in (
        "отчет о движении денежных средств", "отчёт о движении денежных средств",
        "statement of cash flows", "движение денежных средств"
    )):
        return "cash_flow"
    if any(x in low[:1800] for x in (
        "отчет о прибылях и убытках", "отчёт о прибылях и убытках",
        "отчет о совокупном доходе", "отчёт о совокупном доходе",
        "statement of profit or loss", "statement of comprehensive income"
    )):
        return "income"
    return "unknown"


def _metric(label, statement_kind=None):
    low = " ".join(label.lower().split())
    if any(x in low for x in (
        "влияние изменений курсов валют", "влияние изменения курсов валют",
        "эффект изменения валютных курсов", "на начало отчетного периода"
    )):
        return None
    if ("денежные средства и их эквиваленты" in low and
            re.search(r"\\b(влияние|эффект|изменение|изменения)\\b", low)):
        return None
    if "совокупн" in low or "comprehensive" in low:
        if "profit_attributable_parent" in low:
            return None
        if any(x in low for x in ("акционерам", "собственникам", "attributable to owners")):
            return None
    if low.strip(" :.-") in {"прибыль", "прибыль за отчетный период", "profit"}:
        return "net_income"
    matches = [(len(term), key) for key, terms in METRIC_TERMS.items() for term in terms if term in low]
    if not matches:
        return None
    metric = max(matches)[1]
    # Cash is a balance-sheet stock, never an FX movement or cash-flow line.
    if metric == "cash" and statement_kind != "balance":
        return None
    return metric


def _periods(text, metric=None, statement_kind=None):
    low = (text or "").lower()
    kind = statement_kind or _statement_kind(text)
    is_stock = metric in STOCK_METRICS or (metric is None and kind == "balance")
    date_match = re.search(r"на\\s+(30\\s+июня|31\\s+декабря)\\s+(20\\d{2})", low)
    if date_match:
        day_month = "30.06" if date_match.group(1).startswith("30") else "31.12"
        year = int(date_match.group(2))
        if is_stock or kind == "balance":
            return [f"{day_month}.{year}", f"31.12.{year - 1}"]

    annual_match = re.search(
        r"за\\s+год.{0,140}?законч\\w*.{0,80}?(?:31\\s+декабря\\s+)?(20\\d{2})",
        low, re.S
    )
    years = sorted({int(y) for y in re.findall(r"\\b(?:19|20)\\d{2}\\b", text or "")}, reverse=True)
    current = int(annual_match.group(1)) if annual_match else (years[0] if years else None)
    comparative = current - 1 if current else None
    if any(x in low for x in ("за шестимесячный период", "за 6 месяцев", "за шесть месяцев")):
        return [f"1П {current}" if current else "Период не определен",
                f"1П {comparative}" if comparative else "Сравнительный период не определен"]
    if any(x in low for x in ("за девятимесячный период", "за 9 месяцев", "за девять месяцев")):
        return [f"9М {current}" if current else "Период не определен",
                f"9М {comparative}" if comparative else "Сравнительный период не определен"]
    if any(x in low for x in ("за трехмесячный период", "за 3 месяца", "за три месяца")):
        return [f"3М {current}" if current else "Период не определен",
                f"3М {comparative}" if comparative else "Сравнительный период не определен"]
    if current and comparative and annual_match:
        if is_stock or kind == "balance":
            return [f"31.12.{current}", f"31.12.{comparative}"]
        return [f"FY{current}", f"FY{comparative}"]
    if current and comparative:
        return [str(current), str(comparative)]
    return ["Период не определен", "Сравнительный период не определен"]


def find_candidates(pages, pdf_path=None):
    """Extract labelled numeric rows with source page, statement-aware period and scale evidence."""
    results, seen = [], set()
    document_unit = detect_unit("\\n".join(p.get("text", "") for p in pages))
    for page in pages:
        text = page.get("text") or ""
        if not text.strip():
            continue
        unit = detect_unit(text)
        if unit.multiplier is None and document_unit.multiplier is not None:
            unit = document_unit
        if unit.currency is None and document_unit.currency is not None:
            unit.currency = document_unit.currency
        kind = _statement_kind(text)
        if pdf_path:
            from core.pdf_parser import extract_visual_rows
            for _, label, cells in extract_visual_rows(pdf_path, page["page"]):
                if not cells or not label:
                    continue
                metric = _metric(label, kind)
                parsed = [_parse_number(x) for x in cells]
                parsed = [x for x in parsed if x is not None]
                if metric and parsed:
                    periods = _periods(text, metric, kind)
                    for idx, value in enumerate(parsed[:2]):
                        period = periods[min(idx, 1)]
                        key = (metric, period, value, page["page"], label)
                        if key not in seen:
                            seen.add(key)
                            results.append({"metric": metric, "label_raw": label[:250], "value": value,
                                "period": period, "currency": unit.currency or ("RUB" if "руб" in text.lower() else None),
                                "unit": unit.unit, "multiplier": unit.multiplier,
                                "normalized_value": value * unit.multiplier if unit.multiplier else None,
                                "page": page["page"], "statement_kind": kind,
                                "source_text": label + " | " + " | ".join(cells),
                                "status": "extracted_needs_review" if unit.multiplier else "needs_unit_confirmation"})
        is_primary_statement = any(term in text[:900].lower() for term in (
            "отчет о финансовом положении", "отчет о прибылях и убытках",
            "отчет о движении денежных средств", "отчет о совокупном доходе",
            "statement of financial position", "statement of profit or loss",
            "statement of cash flows"
        ))
        if page.get("ocr_used") and is_primary_statement:
            periods = _periods(text, statement_kind=kind)
            for line in text.splitlines():
                line = line.strip()
                metric = _metric(line, kind)
                if not metric:
                    continue
                line_for_numbers = re.sub(r"(?i)прим\\.?\\s*\\d+", "", line)
                line_for_numbers = re.sub(r"(?i)(денежные средства и их эквиваленты)\\s+\\d\\s+", r"\\1 ", line_for_numbers)
                tokens = re.findall(r"(?<!\\w)\\(?[-+]?\\d+(?:['’]\\d{3})*(?:[,.]\\d+)?\\)?(?!\\w)", line_for_numbers)
                parsed = [_parse_number(token) for token in tokens]
                parsed = [value for value in parsed if value is not None]
                for idx, value in enumerate(parsed[:2]):
                    results.append({"metric": metric, "label_raw": line[:250], "value": value,
                        "period": periods[min(idx, 1)], "currency": unit.currency,
                        "unit": unit.unit, "multiplier": unit.multiplier,
                        "normalized_value": value * unit.multiplier if unit.multiplier else None,
                        "page": page["page"], "statement_kind": kind, "source_text": line,
                        "status": "ocr_needs_review"})
    return results
