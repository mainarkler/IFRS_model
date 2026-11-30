from decimal import Decimal
import pytest
from valuation.nrv import calculate_nrv, inventory_write_down
from valuation.enterprise_value import calculate_ev
from valuation.pe_ratio import calculate_pe


def test_nrv_requires_all_inputs():
    with pytest.raises(ValueError):
        calculate_nrv(100, None, 2)


def test_nrv_and_write_down():
    assert calculate_nrv(Decimal("100"), Decimal("5"), Decimal("3")) == Decimal("92")
    assert inventory_write_down(Decimal("110"), Decimal("92")) == Decimal("18")
    assert inventory_write_down(Decimal("90"), Decimal("92")) == Decimal("0")


def test_ev_requires_explicit_nci_and_preferred_equity():
    with pytest.raises(ValueError):
        calculate_ev(100, 20, 10)
    assert calculate_ev(100, 20, 10, nci=0, preferred_equity=0) == Decimal("110")


def test_lease_liabilities_are_separate_and_opt_in():
    base = calculate_ev(100, 20, 10, nci=0, preferred_equity=0)
    with pytest.raises(ValueError):
        calculate_ev(100, 20, 10, nci=0, preferred_equity=0, include_leases=True)
    with_leases = calculate_ev(100, 20, 10, nci=0, preferred_equity=0,
                               lease_liabilities=15, include_leases=True)
    assert with_leases - base == Decimal("15")


@pytest.mark.parametrize("earnings", [0, -1, None])
def test_pe_not_calculated_for_nonpositive_or_missing_earnings(earnings):
    assert calculate_pe(100, earnings) is None


def test_pe_positive_earnings():
    assert calculate_pe(100, 20) == Decimal("5")
