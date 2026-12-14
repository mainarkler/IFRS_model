from core.unit_normalizer import detect_unit


def test_detect_million_word_forms():
    unit = detect_unit("(в миллионах рублей)")
    assert unit.currency == "RUB"
    assert unit.multiplier == 1_000_000


def test_detect_thousand_word_forms():
    unit = detect_unit("(в тысячах рублей)")
    assert unit.currency == "RUB"
    assert unit.multiplier == 1_000
