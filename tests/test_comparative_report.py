from analytics.comparative_report import build_comparative_report


def fact(metric, value, period, page=3):
    return {"metric": metric, "value": value, "normalized_value": value,
            "period": period, "page": page, "label_raw": metric,
            "status": "extracted_needs_review"}


def test_ebitda_and_net_debt_multiple_periods():
    docs = [
        {"name": "2024.pdf", "candidates": [
            fact("operating_profit", 100, "FY2024"),
            fact("depreciation_amortization", 20, "FY2024"),
            fact("borrowings_current", 30, "31.12.2024"),
            fact("borrowings_noncurrent", 70, "31.12.2024"),
            fact("cash", 10, "31.12.2024"),
            fact("revenue", 500, "FY2024"),
        ]},
        {"name": "2025.pdf", "candidates": [
            fact("operating_profit", 120, "FY2025"),
            fact("depreciation_amortization", 30, "FY2025"),
            fact("borrowings_current", 25, "31.12.2025"),
            fact("borrowings_noncurrent", 65, "31.12.2025"),
            fact("cash", 20, "31.12.2025"),
            fact("revenue", 600, "FY2025"),
        ]},
    ]
    report = build_comparative_report(docs)
    ebitda = next(x for x in report["rows"] if x["Показатель"] == "EBITDA")
    net_debt = next(x for x in report["rows"] if x["Показатель"] == "Чистый долг (без аренды)")
    ratio = next(x for x in report["rows"] if x["Показатель"] == "Чистый долг / EBITDA")
    assert ebitda["FY2024"] == 120
    assert ebitda["FY2025"] == 150
    assert ebitda["FY2025 | Δ"] == 30
    assert net_debt["31.12.2024"] == 90
    assert net_debt["31.12.2025"] == 70
    assert ratio["FY2025"] == 70 / 150


def test_interim_leverage_joins_flow_period_to_same_date_snapshot():
    docs = [{"name": "H1.pdf", "candidates": [
        fact("operating_profit", 155, "1П 2025"),
        fact("depreciation_amortization", -53, "1П 2025"),
        fact("borrowings_current", 20, "30.06.2025"),
        fact("borrowings_noncurrent", 80, "30.06.2025"),
        fact("cash", 10, "30.06.2025"),
    ]}]
    report = build_comparative_report(docs)
    ratio = next(x for x in report["rows"] if x["Показатель"] == "Чистый долг / EBITDA")
    assert ratio["1П 2025"] == 90 / 208


def test_duplicate_same_value_keeps_all_source_pages():
    docs = [{"name": "annual.pdf", "candidates": [
        fact("net_income", 100, "FY2025", 6),
        fact("net_income", 100, "FY2025", 7),
    ]}]
    report = build_comparative_report(docs)
    assert report["warnings"] == []
    source = next(x for x in report["sources"] if x["Показатель"] == "Чистая прибыль")
    assert source["Страницы"] == [6, 7]


def test_conflicting_values_are_not_silently_overwritten():
    docs = [{"name": "annual.pdf", "candidates": [
        fact("net_income", 100, "FY2025", 6),
        fact("net_income", 99, "FY2025", 7),
    ]}]
    report = build_comparative_report(docs)
    assert report["warnings"]
    row = next(x for x in report["rows"] if x["Показатель"] == "Чистая прибыль")
    assert row["FY2025"] == 100


def test_missing_components_do_not_become_zero():
    report = build_comparative_report([{"name": "one.pdf", "candidates": [
        fact("operating_profit", 100, "FY2024"),
        fact("cash", 10, "31.12.2024"),
    ]}])
    ebitda = next(x for x in report["rows"] if x["Показатель"] == "EBITDA")
    net_debt = next(x for x in report["rows"] if x["Показатель"] == "Чистый долг (без аренды)")
    assert ebitda["FY2024"] is None
    assert net_debt["31.12.2024"] is None
