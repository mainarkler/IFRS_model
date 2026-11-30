"""Enterprise value with explicit treatment of lease liabilities and minority interests."""
from decimal import Decimal, InvalidOperation


def _number(value, name):
    if value is None:
        raise ValueError(f"{name} is required; pass Decimal('0') only when confirmed zero")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{name} must be numeric") from None
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    return result


def calculate_ev(market_cap, debt, cash, nci=None, preferred_equity=None,
                 lease_liabilities=None, include_leases=False):
    """EV = equity value + debt + NCI + preferred equity - cash.

    NCI and preferred equity must be explicitly supplied (zero is valid).
    Lease liabilities are excluded by default; when include_leases=True they
    become a required, separately identified component.
    """
    values = {
        "market_cap": _number(market_cap, "market_cap"),
        "debt": _number(debt, "debt"),
        "cash": _number(cash, "cash"),
        "nci": _number(nci, "nci"),
        "preferred_equity": _number(preferred_equity, "preferred_equity"),
    }
    leases = Decimal("0")
    if include_leases:
        leases = _number(lease_liabilities, "lease_liabilities")
    if any(v < 0 for v in values.values()) or leases < 0:
        raise ValueError("EV components cannot be negative")
    return (values["market_cap"] + values["debt"] + values["nci"]
            + values["preferred_equity"] + leases - values["cash"])
