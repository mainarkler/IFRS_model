from core.ifrs_classifier import _metric, _statement_kind, _periods
from core.pdf_parser import _numeric_columns


def test_samolet_statement_heading_variants_are_classified():
    assert _statement_kind("Консолидированный отчет о прибыли или убытке и прочем совокупном доходе") == "income"
    assert _statement_kind("Консолидированный отчет о движении денежных средств") == "cash_flow"


def test_samolet_operating_profit_and_depreciation_labels():
    assert _metric("Результаты операционной деятельности", "income") == "operating_profit"
    assert _metric("Амортизация", "cash_flow") == "depreciation_amortization"


def test_samolet_interim_period_is_half_year():
    text = "Консолидированный отчет о прибыли или убытке за 6 месяцев, закончившихся 30 июня 2026 года"
    assert _periods(text, "revenue", "income") == ["1П 2026", "1П 2025"]


def test_note_reference_column_is_excluded_from_numeric_columns():
    fragments = [
        (10, 330, "11"), (10, 420, "8 376"), (10, 510, "7 937"),
        (20, 330, "12"), (20, 420, "34 877"), (20, 510, "34 020"),
        (30, 330, "13"), (30, 420, "10 966"), (30, 510, "11 194"),
    ]
    assert _numeric_columns(fragments) < 420
    assert _numeric_columns(fragments) > 390
