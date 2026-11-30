def calculate_ev(market_cap, debt, cash, nci=0.0, preferred_equity=0.0):
    if any(x is None for x in (market_cap, debt, cash)):
        return None
    return float(market_cap) + float(debt) + float(nci or 0) + float(preferred_equity or 0) - float(cash)
