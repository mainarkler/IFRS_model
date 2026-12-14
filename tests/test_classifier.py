from core.ifrs_classifier import _periods, _parse_number, _metric


def test_periods_are_not_hardcoded_to_2026():
    assert _periods("За шестимесячный период 2024 и 2023") == ["1П 2024", "1П 2023"]


def test_balance_sheet_periods_remain_snapshot_dates():
    text = "Отчет о финансовом положении на 30 июня 2025 года"
    assert _periods(text, "cash") == ["30.06.2025", "31.12.2024"]


def test_annual_flow_period_is_fiscal_year_not_snapshot():
    text = "Отчет о прибылях и убытках за год, закончившийся 31 декабря 2025 г. Аудиторское заключение 10 февраля 2026 года"
    assert _periods(text, "revenue") == ["FY2025", "FY2024"]


def test_number_parsing_parentheses_and_decimal_comma():
    assert _parse_number("(1 234,5)") == -1234.5


def test_number_parsing_apostrophe_thousands_separator():
    assert _parse_number("1'445'593") == 1445593.0
    assert _parse_number("(107'183)") == -107183.0


def test_cash_is_not_classified_from_fx_effect_or_non_balance_statement():
    assert _metric("Влияние изменений курсов валют на денежные средства и их эквиваленты", "cash_flow") is None
    assert _metric("Денежные средства и их эквиваленты", "cash_flow") is None


def test_cash_is_classified_on_balance_sheet():
    assert _metric("Денежные средства и их эквиваленты", "balance") == "cash"


def test_comprehensive_income_attribution_is_not_parent_profit():
    assert _metric("Совокупный доход, относящийся к акционерам материнской компании", "income") is None
