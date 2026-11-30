"""Price / earnings calculation with explicit loss and missing-data handling."""
from decimal import Decimal, InvalidOperation


def calculate_pe(market_cap, net_income_attributable):
    if market_cap is None or net_income_attributable is None:
        return None
    try:
        market = Decimal(str(market_cap))
        earnings = Decimal(str(net_income_attributable))
    except (InvalidOperation, ValueError):
        return None
    if not market.is_finite() or not earnings.is_finite() or market < 0 or earnings <= 0:
        return None
    return market / earnings
