"""IAS 2 net realisable value calculations. Missing inputs are never assumed to be zero."""
from decimal import Decimal, InvalidOperation


def _required(value, name):
    if value is None:
        raise ValueError(f"{name} is required")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{name} must be numeric") from None
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    return result


def calculate_nrv(estimated_selling_price, costs_to_complete, costs_to_sell):
    """NRV = estimated selling price less both directly attributable costs."""
    selling = _required(estimated_selling_price, "estimated_selling_price")
    completion = _required(costs_to_complete, "costs_to_complete")
    selling_cost = _required(costs_to_sell, "costs_to_sell")
    if min(selling, completion, selling_cost) < 0:
        raise ValueError("NRV inputs cannot be negative")
    return selling - completion - selling_cost


def inventory_write_down(cost, nrv):
    carrying_amount = _required(cost, "cost")
    net_realizable_value = _required(nrv, "nrv")
    if carrying_amount < 0 or net_realizable_value < 0:
        raise ValueError("Cost and NRV cannot be negative")
    return max(carrying_amount - net_realizable_value, Decimal("0"))
