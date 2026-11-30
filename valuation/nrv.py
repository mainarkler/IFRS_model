def calculate_nrv(estimated_selling_price, costs_to_complete=0.0, costs_to_sell=0.0):
    # IAS 2: estimated selling price less costs to complete and sell.
    if estimated_selling_price is None:
        return None
    return float(estimated_selling_price) - float(costs_to_complete or 0) - float(costs_to_sell or 0)

def inventory_write_down(cost, nrv):
    if cost is None or nrv is None:
        return None
    return max(float(cost) - float(nrv), 0.0)
