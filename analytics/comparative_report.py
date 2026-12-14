"""Period-over-period IFRS report analytics with explicit source lineage."""
from collections import defaultdict
import re

METRIC_LABELS = {
    "revenue":"Выручка","cost_of_sales":"Себестоимость продаж","gross_profit":"Валовая прибыль",
    "operating_profit":"Операционная прибыль (EBIT)","depreciation_amortization":"Амортизация (D&A)",
    "finance_costs":"Финансовые расходы","profit_before_tax":"Прибыль до налогообложения",
    "net_income":"Чистая прибыль","profit_attributable_parent":"Прибыль собственников материнской компании",
    "inventories":"Запасы","cash":"Денежные средства","borrowings_current":"Краткосрочные кредиты и займы",
    "borrowings_noncurrent":"Долгосрочные кредиты и займы","lease_liabilities":"Обязательства по аренде",
    "nci":"Неконтролирующая доля","operating_cash_flow":"Операционный денежный поток","capex":"Капитальные затраты",
    "current_assets":"Оборотные активы","current_liabilities":"Краткосрочные обязательства",
    "total_assets":"Активы всего","total_equity":"Капитал всего"
}

FLOW_METRICS = {
    "revenue", "cost_of_sales", "gross_profit", "operating_profit",
    "depreciation_amortization", "finance_costs", "profit_before_tax",
    "net_income", "profit_attributable_parent", "operating_cash_flow", "capex",
    "EBITDA", "Маржа EBITDA, %", "Чистый долг / EBITDA", "Долг / EBITDA", "CFO / EBITDA",
}


def _period_key(value):
    s = str(value or "")
    m = re.fullmatch(r"FY(20\\d{2})", s)
    if m: return (int(m.group(1)), 12, 1)
    m = re.search(r"(?:1П|9М|3М)\\s*(20\\d{2})", s)
    if m: return (int(m.group(1)), {"3М":3,"1П":6,"9М":9}[s[:2]], 1)
    m = re.search(r"(\\d{2})\\.(\\d{2})\\.(20\\d{2})", s)
    if m:return (int(m.group(3)),int(m.group(2)),0)
    m = re.search(r"(20\\d{2})",s)
    return (int(m.group(1)),0,0) if m else (0,0,0)


def _previous_period(period, periods, is_flow):
    """Like-for-like prior year for flows; prior available snapshot for balances."""
    if is_flow:
        m = re.fullmatch(r"(1П|9М|3М)\\s+(20\\d{2})", str(period))
        if m: return f"{m.group(1)} {int(m.group(2)) - 1}"
        m = re.fullmatch(r"FY(20\\d{2})", str(period))
        if m: return f"FY{int(m.group(1)) - 1}"
        m = re.fullmatch(r"(20\\d{2})", str(period))
        if m: return str(int(m.group(1)) - 1)
        return None
    try:
        index = periods.index(period)
    except ValueError:
        return None
    return periods[index - 1] if index > 0 else None


def _add_deltas(row, values, periods, is_flow):
    for period, current in zip(periods, values):
        previous_period = _previous_period(period, periods, is_flow)
        previous = row.get(previous_period) if previous_period else None
        row[period + " | Δ"] = current - previous if current is not None and previous is not None else None
        row[period + " | Δ%"] = (current / previous - 1) * 100 if current is not None and previous not in (None, 0) else None


def _matching_snapshot(period):
    m = re.fullmatch(r"1П\\s+(20\\d{2})", str(period))
    if m: return f"30.06.{m.group(1)}"
    m = re.fullmatch(r"FY(20\\d{2})", str(period))
    if m: return f"31.12.{m.group(1)}"
    return None


def build_comparative_report(documents):
    """Build a period table without conflating flow periods and balance-sheet dates."""
    by_period = defaultdict(dict)
    lineage = defaultdict(dict)
    warnings = []
    for doc in documents:
        for fact in doc.get("candidates", []):
            metric, period = fact.get("metric"), fact.get("period")
            value = fact.get("normalized_value")
            if value is None or not metric or not period:
                continue
            key = str(period)
            numeric = float(value)
            if metric in by_period[key] and by_period[key][metric] != numeric:
                warnings.append(f"Неоднозначное значение {metric} за {key}; конфликт на странице {fact.get('page')}, проверьте документы.")
                continue
            by_period[key][metric] = numeric
            source = lineage[key].setdefault(metric, {
                "Документ": doc.get("name"), "Страница": fact.get("page"),
                "Страницы": [], "Исходная строка": fact.get("label_raw"),
                "Статус извлечения": fact.get("status")
            })
            if fact.get("page") is not None and fact.get("page") not in source["Страницы"]:
                source["Страницы"].append(fact.get("page"))
    periods = sorted(by_period, key=_period_key)
    rows = []
    for metric, label in METRIC_LABELS.items():
        vals = [by_period[p].get(metric) for p in periods]
        if not any(v is not None for v in vals):
            continue
        row = {"Показатель": label, "Тип": "Фактический"}
        for p, value in zip(periods, vals): row[p] = value
        _add_deltas(row, vals, periods, metric in FLOW_METRICS)
        rows.append(row)

    derived = {
        "EBITDA": lambda d: d["operating_profit"] + abs(d["depreciation_amortization"]),
        "Маржа EBITDA, %": lambda d: (d["operating_profit"] + abs(d["depreciation_amortization"])) / d["revenue"] * 100 if d["revenue"] else None,
        "Финансовый долг (без аренды)": lambda d: d["borrowings_current"] + d["borrowings_noncurrent"],
        "Чистый долг (без аренды)": lambda d: d["borrowings_current"] + d["borrowings_noncurrent"] - d["cash"],
        "Чистый долг (с арендой)": lambda d: d["borrowings_current"] + d["borrowings_noncurrent"] + d["lease_liabilities"] - d["cash"],
        "Чистый долг / EBITDA": lambda d: (d["borrowings_current"] + d["borrowings_noncurrent"] - d["cash"]) / (d["operating_profit"] + abs(d["depreciation_amortization"])) if (d["operating_profit"] + abs(d["depreciation_amortization"])) > 0 else None,
        "Долг / EBITDA": lambda d: (d["borrowings_current"] + d["borrowings_noncurrent"]) / (d["operating_profit"] + abs(d["depreciation_amortization"])) if (d["operating_profit"] + abs(d["depreciation_amortization"])) > 0 else None,
        "Net Debt / Equity, %": lambda d: (d["borrowings_current"] + d["borrowings_noncurrent"] - d["cash"]) / d["total_equity"] * 100 if d["total_equity"] else None,
        "Текущая ликвидность": lambda d: d["current_assets"] / d["current_liabilities"] if d["current_liabilities"] else None,
        "CFO / EBITDA": lambda d: d["operating_cash_flow"] / (d["operating_profit"] + abs(d["depreciation_amortization"])) if (d["operating_profit"] + abs(d["depreciation_amortization"])) > 0 else None,
    }
    required = {
        "EBITDA": {"operating_profit", "depreciation_amortization"},
        "Маржа EBITDA, %": {"operating_profit", "depreciation_amortization", "revenue"},
        "Финансовый долг (без аренды)": {"borrowings_current", "borrowings_noncurrent"},
        "Чистый долг (без аренды)": {"borrowings_current", "borrowings_noncurrent", "cash"},
        "Чистый долг (с арендой)": {"borrowings_current", "borrowings_noncurrent", "lease_liabilities", "cash"},
        "Чистый долг / EBITDA": {"operating_profit", "depreciation_amortization", "borrowings_current", "borrowings_noncurrent", "cash"},
        "Долг / EBITDA": {"operating_profit", "depreciation_amortization", "borrowings_current", "borrowings_noncurrent"},
        "Net Debt / Equity, %": {"borrowings_current", "borrowings_noncurrent", "cash", "total_equity"},
        "Текущая ликвидность": {"current_assets", "current_liabilities"},
        "CFO / EBITDA": {"operating_profit", "depreciation_amortization", "operating_cash_flow"},
    }
    for label, formula in derived.items():
        values = []
        row = {"Показатель": label, "Тип": "Расчётный"}
        for period in periods:
            data = dict(by_period[period])
            snapshot = _matching_snapshot(period)
            if snapshot:
                data.update(by_period.get(snapshot, {}))
            value = formula(data) if required[label].issubset(data) else None
            values.append(value)
            row[period] = value
        _add_deltas(row, values, periods, label in FLOW_METRICS)
        rows.append(row)

    source_rows = []
    for period in periods:
        for metric, src in lineage[period].items():
            source_rows.append({"Период": period, "Показатель": METRIC_LABELS.get(metric, metric), **src})
    return {"periods": periods, "rows": rows, "sources": source_rows, "warnings": warnings}
