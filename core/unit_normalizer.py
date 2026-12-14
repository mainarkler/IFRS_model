import re
from dataclasses import dataclass
from typing import Optional

@dataclass
class UnitDetection:
    currency: Optional[str]
    unit: Optional[str]
    multiplier: Optional[float]
    confidence: str
    evidence: str


def detect_unit(text: str) -> UnitDetection:
    t = (text or "").lower().replace("\u00a0", " ")
    currency = None
    # Word-aware matching prevents the issuer name "ЕвроТранс" being read as EUR.
    if re.search(r"российск\w*\s+руб|рубл\w*|\brub\b", t):
        currency = "RUB"
    elif re.search(r"\busd\b|доллар\w*", t):
        currency = "USD"
    elif re.search(r"\beur\b|(?<![а-яё])евро(?![а-яё])", t):
        currency = "EUR"
    elif re.search(r"\bcny\b|юан\w*", t):
        currency = "CNY"
    elif re.search(r"\bkzt\b|тенге", t):
        currency = "KZT"

    patterns = [
        (r"\bтыс(?:\.|яч(?:а|ах)?)?\b|тысяч\w*|\bthousands?\b", "thousand", 1_000.0),
        (r"\bмлн(?:\.|\b)|миллион\w*|\bmillions?\b", "million", 1_000_000.0),
        (r"\bмлрд(?:\.|\b)|миллиард\w*|\bbillions?\b", "billion", 1_000_000_000.0),
    ]
    for pattern, unit, multiplier in patterns:
        if re.search(pattern, t):
            return UnitDetection(currency, unit, multiplier, "candidate", text[:500])
    return UnitDetection(currency, None, None, "unknown", text[:500])


def normalize_value(value, multiplier):
    if value is None or multiplier is None:
        return None
    return float(value) * float(multiplier)
