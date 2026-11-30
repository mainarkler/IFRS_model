"""Canonical, auditable financial fact model."""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional


@dataclass
class FinancialFact:
    metric: str
    value: Optional[Decimal]
    period_start: Optional[str] = None
    period_end: Optional[str] = None
    period_type: Optional[str] = None  # instant, duration, TTM
    currency: Optional[str] = None
    source_unit: Optional[str] = None
    multiplier: Optional[Decimal] = None
    normalized_value: Optional[Decimal] = None
    page: Optional[int] = None
    source_text: str = ""
    source_file: str = ""
    label_raw: str = ""
    status: str = "needs_review"
    confidence: Optional[Decimal] = None
    notes: str = ""

    def normalize(self):
        if self.value is None or self.multiplier is None:
            self.normalized_value = None
            return None
        self.normalized_value = self.value * self.multiplier
        return self.normalized_value

    def approve(self):
        if self.value is None:
            raise ValueError("A fact without a numeric value cannot be approved")
        if self.currency is None or self.multiplier is None:
            raise ValueError("Currency and multiplier must be confirmed before approval")
        self.normalize()
        self.status = "approved"
        return self


@dataclass
class ValuationInputs:
    market_cap: Optional[Decimal] = None
    financial_debt_current: Optional[Decimal] = None
    financial_debt_noncurrent: Optional[Decimal] = None
    cash: Optional[Decimal] = None
    nci: Optional[Decimal] = None
    preferred_equity: Optional[Decimal] = None
    lease_liabilities: Optional[Decimal] = None
    net_income_attributable: Optional[Decimal] = None
    currency: Optional[str] = None
    include_leases: bool = False

    @property
    def total_financial_debt(self):
        if self.financial_debt_current is None or self.financial_debt_noncurrent is None:
            return None
        return self.financial_debt_current + self.financial_debt_noncurrent
