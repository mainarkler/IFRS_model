import re
from core.unit_normalizer import detect_unit

METRIC_TERMS = {
    "profit_attributable_parent": ["акционеров материнской компании", "прибыль, относящаяся к собственникам", "attributable to owners of the parent"],
    "revenue": ["выручка", "revenue", "sales"],
    "cost_of_sales": ["себестоимость продаж", "cost of sales"],
    "gross_profit": ["валовая прибыль", "gross profit"],
    "operating_profit": ["операционная прибыль", "operating profit", "ebit"],
    "finance_costs": ["затраты по финансированию", "finance costs"],
    "profit_before_tax": ["прибыль до налогообложения", "profit before tax"],
    "net_income": ["чистая прибыль", "чистый убыток", "profit for the period", "net profit", "net income"],
    "inventories": ["итого запасов", "запасы", "inventories"],
    "cash": ["итого денежные средства и их эквиваленты", "денежные средства и их эквиваленты на конец года", "cash and cash equivalents"],
    "borrowings_current": ["краткосрочные кредиты и займы", "краткосрочные кредиты", "current borrowings", "short-term borrowings"],
    "borrowings_noncurrent": ["долгосрочные кредиты и займы", "долгосрочные кредиты", "non-current borrowings", "long-term borrowings"],
    "lease_liabilities": ["обязательства по аренде", "lease liabilities"],
    "nci": ["неконтролирующая доля", "non-controlling interests"],
    "operating_cash_flow": ["чистые денежные потоки использованные в операционной деятельности", "net cash from operating activities"],
    "capex": ["приобретение основных средств", "purchase of property, plant"],
}


def _parse_number(raw):
    s = raw.strip().replace("\u00a0", "").replace(" ", "")
    if s in {"–", "-"}:
        return None
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace(",", ".")
    try:
        value = float(s)
        return -value if negative else value
    except ValueError:
        return None


def _metric(label):
    low = " ".join(label.lower().split())
    matches = [(len(term), key) for key, terms in METRIC_TERMS.items() for term in terms if term in low]
    return max(matches)[1] if matches else None


def _periods(text):
    low = text.lower()
    if "на 30 июня" in low and "на 31 декабря" in low:
        return ["30.06.2026", "31.12.2025"]
    if "за шестимесячный период" in low or "за 6 месяцев" in low or "за шесть месяцев" in low:
        return ["1П 2026", "1П 2025"]
    if "за девятимесячный период" in low or "за 9 месяцев" in low:
        return ["9М 2026", "9М 2025"]
    if "за трехмесячный период" in low or "за 3 месяца" in low:
        return ["1К 2026", "1К 2025"]
    if "на 30 июня" in low:
        return ["30.06.2026", "31.12.2025"]
    return ["Период не определен", "Сравнительный период не определен"]


def find_candidates(pages, pdf_path=None):
    """Extract labelled numeric rows with source page, period and scale evidence."""
    results, seen = [], set()
    document_unit = detect_unit("\n".join(p.get("text", "") for p in pages))
    for page in pages:
        text = page.get("text") or ""
        if not text.strip():
            continue
        unit = detect_unit(text)
        if unit.multiplier is None and document_unit.multiplier is not None:
            unit = document_unit
        if unit.currency is None and document_unit.currency is not None:
            unit.currency = document_unit.currency
        periods = _periods(text)
        if pdf_path:
            from core.pdf_parser import extract_visual_rows
            pending = ""
            for _, label, cells in extract_visual_rows(pdf_path, page["page"]):
                if label:
                    pending = (pending + " " + label).strip()
                if not cells or not pending:
                    continue
                metric = _metric(pending)
                parsed = [_parse_number(x) for x in cells]
                parsed = [x for x in parsed if x is not None]
                if metric and parsed:
                    key = (metric, page["page"], pending, tuple(parsed))
                    if key not in seen:
                        seen.add(key)
                        for idx, value in enumerate(parsed[:2]):
                            results.append({"metric": metric, "label_raw": pending[:250], "value": value,
                                "period": periods[min(idx, 1)], "currency": unit.currency or ("RUB" if "руб" in text.lower() else None),
                                "unit": unit.unit, "multiplier": unit.multiplier,
                                "normalized_value": value * unit.multiplier if unit.multiplier else None,
                                "page": page["page"], "source_text": pending + " | " + " | ".join(cells),
                                "status": "extracted_needs_review" if unit.multiplier else "needs_unit_confirmation"})
                pending = ""
        # Do not scrape arbitrary numbers from prose: geometry parser is authoritative for table rows.
    return results
