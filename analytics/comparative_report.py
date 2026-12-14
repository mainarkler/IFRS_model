"""Period-over-period IFRS report analytics with explicit source lineage."""
from collections import defaultdict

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

def _period_key(value):
    import re
    s=str(value or "")
    m=re.search(r"(?:1П|9М|3М)\s*(20\d{2})",s)
    if m: return (int(m.group(1)), {"3М":3,"1П":6,"9М":9}[s[:2]], 1)
    m=re.search(r"(\d{2})\.(\d{2})\.(20\d{2})",s)
    if m:return (int(m.group(3)),int(m.group(2)),0)
    m=re.search(r"(20\d{2})",s)
    return (int(m.group(1)),0,0) if m else (0,0,0)


FLOW_METRICS = {
    "revenue", "cost_of_sales", "gross_profit", "operating_profit",
    "depreciation_amortization", "finance_costs", "profit_before_tax",
    "net_income", "profit_attributable_parent", "operating_cash_flow", "capex",
    "EBITDA", "Маржа EBITDA, %", "Чистый долг / EBITDA", "Долг / EBITDA", "CFO / EBITDA",
}


def _previous_period(period, periods, is_flow):
    """Return a like-for-like prior period for flows, prior snapshot for balances."""
    import re
    if is_flow:
        m = re.fullmatch(r"(1П|9М|3М)\s+(20\d{2})", str(period))
        if m:
            return f"{m.group(1)} {int(m.group(2)) - 1}"
        m = re.fullmatch(r"31\.12\.(20\d{2})", str(period))
        if m:
            return f"31.12.{int(m.group(1)) - 1}"
        m = re.fullmatch(r"(20\d{2})", str(period))
        if m:
            return str(int(m.group(1)) - 1)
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

def build_comparative_report(documents):
    """documents: [{name, candidates}]. Values are normalized only when multiplier is known."""
    by_period=defaultdict(dict); lineage=defaultdict(dict); warnings=[]
    for doc in documents:
        for fact in doc.get("candidates",[]):
            metric=fact.get("metric"); period=fact.get("period")
            value=fact.get("normalized_value")
            if value is None or not metric or not period:
                continue
            key=str(period)
            # Align interim statement-of-financial-position snapshots with the
            # six-month income-statement period ending on the same date.
            if key.startswith("30.06."):
                key = "1П " + key[-4:]
            # Do not silently overwrite repeated facts within one period.
            if metric in by_period[key] and by_period[key][metric] != value:
                warnings.append(f"Неоднозначное значение {metric} за {key}; проверьте документы и страницы.")
                continue
            by_period[key][metric]=float(value)
            lineage[key][metric]={"Документ":doc.get("name"),"Страница":fact.get("page"),
                                  "Исходная строка":fact.get("label_raw"),"Статус извлечения":fact.get("status")}
    periods=sorted(by_period,key=_period_key)
    rows=[]
    for metric,label in METRIC_LABELS.items():
        vals=[by_period[p].get(metric) for p in periods]
        if not any(v is not None for v in vals): continue
        row={"Показатель":label,"Тип":"Фактический"}
        for i,p in enumerate(periods):
            row[p]=vals[i]
        _add_deltas(row, vals, periods, metric in FLOW_METRICS)
        rows.append(row)
    # Derive only when all required components exist in the same period.
    derived={
        "EBITDA":lambda d: d["operating_profit"]+abs(d["depreciation_amortization"]),
        "Маржа EBITDA, %":lambda d: (d["operating_profit"]+abs(d["depreciation_amortization"]))/d["revenue"]*100 if d["revenue"] else None,
        "Финансовый долг (без аренды)":lambda d:d["borrowings_current"]+d["borrowings_noncurrent"],
        "Чистый долг (без аренды)":lambda d:d["borrowings_current"]+d["borrowings_noncurrent"]-d["cash"],
        "Чистый долг (с арендой)":lambda d:d["borrowings_current"]+d["borrowings_noncurrent"]+d["lease_liabilities"]-d["cash"],
        "Чистый долг / EBITDA":lambda d:(d["borrowings_current"]+d["borrowings_noncurrent"]-d["cash"])/(d["operating_profit"]+abs(d["depreciation_amortization"])) if (d["operating_profit"]+abs(d["depreciation_amortization"]))>0 else None,
        "Долг / EBITDA":lambda d:(d["borrowings_current"]+d["borrowings_noncurrent"])/(d["operating_profit"]+abs(d["depreciation_amortization"])) if (d["operating_profit"]+abs(d["depreciation_amortization"]))>0 else None,
        "Net Debt / Equity, %":lambda d:(d["borrowings_current"]+d["borrowings_noncurrent"]-d["cash"])/d["total_equity"]*100 if d["total_equity"] else None,
        "Текущая ликвидность":lambda d:d["current_assets"]/d["current_liabilities"] if d["current_liabilities"] else None,
        "CFO / EBITDA":lambda d:d["operating_cash_flow"]/(d["operating_profit"]+abs(d["depreciation_amortization"])) if (d["operating_profit"]+abs(d["depreciation_amortization"]))>0 else None,
    }
    required={
      "EBITDA":{"operating_profit","depreciation_amortization"},
      "Маржа EBITDA, %":{"operating_profit","depreciation_amortization","revenue"},
      "Финансовый долг (без аренды)":{"borrowings_current","borrowings_noncurrent"},
      "Чистый долг (без аренды)":{"borrowings_current","borrowings_noncurrent","cash"},
      "Чистый долг (с арендой)":{"borrowings_current","borrowings_noncurrent","lease_liabilities","cash"},
      "Чистый долг / EBITDA":{"operating_profit","depreciation_amortization","borrowings_current","borrowings_noncurrent","cash"},
      "Долг / EBITDA":{"operating_profit","depreciation_amortization","borrowings_current","borrowings_noncurrent"},
      "Net Debt / Equity, %":{"borrowings_current","borrowings_noncurrent","cash","total_equity"},
      "Текущая ликвидность":{"current_assets","current_liabilities"},
      "CFO / EBITDA":{"operating_profit","depreciation_amortization","operating_cash_flow"},
    }
    for label,formula in derived.items():
        values=[]
        row={"Показатель":label,"Тип":"Расчётный"}
        for p in periods:
            d=by_period[p]
            value=formula(d) if required[label].issubset(d) else None
            values.append(value); row[p]=value
        _add_deltas(row, values, periods, label in FLOW_METRICS)
        rows.append(row)
    source_rows=[]
    for p in periods:
        for metric,src in lineage[p].items():
            source_rows.append({"Период":p,"Показатель":METRIC_LABELS.get(metric,metric),**src})
    return {"periods":periods,"rows":rows,"sources":source_rows,"warnings":warnings}
