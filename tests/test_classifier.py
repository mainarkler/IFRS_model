from core.ifrs_classifier import _periods, _parse_number


def test_periods_are_not_hardcoded_to_2026():
    assert _periods("За шестимесячный период 2024 и 2023") == ["1П 2024", "1П 2023"]


def test_instant_period_uses_comparative_year():
    assert _periods("На 30 июня 2025 года и 31 декабря 2024 года") == ["30.06.2025", "31.12.2024"]


def test_number_parsing_parentheses_and_decimal_comma():
    assert _parse_number("(1 234,5)") == -1234.5


def test_number_parsing_apostrophe_thousands_separator():
    assert _parse_number("1'445'593") == 1445593.0
    assert _parse_number("(107'183)") == -107183.0


def test_annual_period_uses_statement_year_not_audit_date():
    from core.ifrs_classifier import _periods
    text = "Отчет о прибылях и убытках за год, закончившийся 31 декабря 2025 г. Аудиторское заключение 10 февраля 2026 года"
    assert _periods(text) == ["31.12.2025", "31.12.2024"]
