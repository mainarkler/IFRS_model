def calculate_pe(market_cap, net_income_attributable):
    if market_cap is None or net_income_attributable is None or float(net_income_attributable) <= 0:
        return None
    return float(market_cap) / float(net_income_attributable)
