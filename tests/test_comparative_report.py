from analytics.comparative_report import build_comparative_report


def fact(metric, value, period):
    return {"metric": metric, "value": value, "normalized_value": value,
            "period": period, "page": 3, "label_raw": metric,
            "status": "extracted_needs_review"}


def test_ebitda_and_net_debt_multiple_periods():
    docs = [
        {"name": "2024.pdf", "candidates": [
            fact("operating_profit", 100, "2024"),
            fact("depreciation_amortization", 20, "2024"),
            fact("borrowings_current", 30, "2024"),
            fact("borrowings_noncurrent", 70, "2024"),
            fact("cash", 10, "2024"),
            fact("revenue", 500, "2024"),
        ]},
        {"name": "2025.pdf", "candidates": [
            fact("operating_profit", 120, "2025"),
            fact("depreciation_amortization", 30, "2025"),
            fact("borrowings_current", 25, "2025"),
            fact("borrowings_noncurrent", 65, "2025"),
            fact("cash", 20, "2025"),
            fact("revenue", 600, "2025"),
        ]},
    ]
    report = build_comparative_report(docs)
    ebitda = next(x for x in report["rows"] if x["Показатель"] == "EBITDA")
    net_debt = next(x for x in report["rows"] if x["Показатель"] == "Чистый долг (без аренды)")
    ratio = next(x for x in report["rows"] if x["Показатель"] == "Чистый долг / EBITDA")
    assert ebitda["2024"] == 120
    assert ebitda["2025"] == 150
    assert ebitda["2025 | Δ"] == 30
    assert net_debt["2024"] == 90
    assert net_debt["2025"] == 70
    assert ratio["2025"] == 70 / 150


def test_missing_components_do_not_become_zero():
    report = build_comparative_report([{"name": "one.pdf", "candidates": [
        fact("operating_profit", 100, "2024"),
        fact("cash", 10, "2024"),
    ]}])
    ebitda = next(x for x in report["rows"] if x["Показатель"] == "EBITDA")
    net_debt = next(x for x in report["rows"] if x["Показатель"] == "Чистый долг (без аренды)")
    assert ebitda["2024"] is None
    assert net_debt["2024"] is None
