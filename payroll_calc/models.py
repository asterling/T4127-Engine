"""Pydantic models for API request/response."""

from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, model_validator

from .config import Province, PayPeriod
from .rounding import round_tax

ZERO = Decimal(0)


class DeductionRequest(BaseModel):
    """Input for payroll deduction calculation."""

    province: Province
    pay_period: PayPeriod
    gross_pay: Decimal = Field(description="Regular gross remuneration for the pay period (I), excluding bonus")

    federal_claim_code: int = Field(default=1, ge=0, le=10)
    provincial_claim_code: int = Field(default=1, ge=0, le=10)

    # Optional overrides (default to gross_pay)
    pensionable_earnings: Optional[Decimal] = Field(
        default=None, description="PI - Québec includes bonus, defaults to all pensionable"
    )
    insurable_earnings: Optional[Decimal] = Field(
        default=None, description="IE - Québec includes bonus, defaults to all insurable"
    )

    # Deductions
    rpp_contributions: Decimal = Field(default=ZERO, description="F - RPP/RRSP contributions per period")
    union_dues: Decimal = Field(default=ZERO, description="U1 - union dues per period")
    prescribed_zone: Decimal = Field(default=ZERO, description="HD - annual prescribed zone deduction")
    annual_deductions: Decimal = Field(default=ZERO, description="F1 - annual deductions")
    additional_tax: Decimal = Field(default=ZERO, description="L - additional tax per period")

    # Bonus (non-periodic payment)
    bonus: Decimal = Field(default=ZERO, description="B - bonus/retroactive pay this period")

    # YTD tracking (optional, for mid-year accuracy)
    ytd_cpp: Decimal = Field(default=ZERO, description="D - YTD CPP contributions")
    ytd_cpp2: Decimal = Field(default=ZERO, description="D2 - YTD CPP2 contributions")
    ytd_ei: Decimal = Field(default=ZERO, description="D1 - YTD EI premiums")
    ytd_pensionable: Decimal = Field(default=ZERO, description="PIYTD")

    # Ontario-specific
    dependants_for_reduction: Decimal = Field(
        default=ZERO, description="Y - Ontario tax reduction dependant amount"
    )

    cpp_months: int = Field(default=12, ge=1, le=12, description="PM - months CPP or QPP required")

    # Québec. YTD amounts exclude the current pay.
    ytd_qpp: Decimal = ZERO
    ytd_qpp2: Decimal = ZERO
    ytd_qpip: Decimal = ZERO
    qpip_insurable_earnings: Optional[Decimal] = Field(
        default=None, description="QPIP eligible wages including bonus, independent of EI"
    )
    quebec_claim_amount: Optional[Decimal] = Field(
        default=None, description="TP-1015.3-V line 10, in place of the basic claim"
    )
    quebec_annual_deductions: Decimal = Field(default=ZERO, description="Adjusted J + J1")
    quebec_additional_tax: Decimal = ZERO
    bonus_deductions: Decimal = Field(default=ZERO, description="Deductions specific to this bonus, excluding QPP")
    ytd_bonuses: Decimal = ZERO
    ytd_bonus_deductions: Decimal = Field(default=ZERO, description="Includes prior additional QPP on bonuses")

    @model_validator(mode="before")
    @classmethod
    def check_quebec_fields(cls, data):
        """Reject misspelled deductions instead of silently using zero."""
        if isinstance(data, dict) and data.get("province") == Province.QC:
            unknown = data.keys() - cls.model_fields.keys()
            if unknown:
                raise ValueError(f"Unknown Québec payroll fields: {', '.join(sorted(unknown))}")
        return data

    @model_validator(mode="after")
    def validate_quebec(self):
        """Do not silently apply another jurisdiction's claims or contribution history."""
        if self.province != Province.QC:
            if (self.quebec_claim_amount is not None or self.qpip_insurable_earnings is not None
                    or self.ytd_qpp or self.ytd_qpp2 or self.ytd_qpip or self.quebec_annual_deductions
                    or self.quebec_additional_tax or self.bonus_deductions or self.ytd_bonuses
                    or self.ytd_bonus_deductions):
                raise ValueError("Québec-specific inputs require province QC")
            return self

        if self.ytd_cpp or self.ytd_cpp2:
            raise ValueError("Use ytd_qpp and ytd_qpp2 for QC. Interprovincial transfers are unsupported")
        if self.ytd_qpp2 and not self.ytd_pensionable:
            raise ValueError("ytd_pensionable is required with ytd_qpp2")
        if self.dependants_for_reduction:
            raise ValueError("Ontario dependant reduction does not apply in Québec")
        if self.provincial_claim_code not in (0, 1):
            raise ValueError("QC uses code 0 (no claim), 1 (basic) or quebec_claim_amount")
        if self.provincial_claim_code == 0 and self.quebec_claim_amount is not None:
            raise ValueError("Cannot combine claim code 0 with quebec_claim_amount")
        for name, value in self:
            if isinstance(value, Decimal):
                # Leave room in the Decimal context for annualization and rate products.
                if value < ZERO or value.adjusted() >= 18 or value != round_tax(value):
                    raise ValueError(
                        f"{name} must be non-negative with at most 18 integer digits and two decimal places"
                    )
        if self.bonus_deductions > self.bonus or self.ytd_bonus_deductions > self.ytd_bonuses:
            raise ValueError("Bonus deductions cannot exceed the corresponding bonus")
        if self.bonus:
            if not self.gross_pay:
                raise ValueError("Québec bonus calculation requires regular pay in the same period")
            for earnings in (self.pensionable_earnings, self.insurable_earnings, self.qpip_insurable_earnings):
                if earnings is not None and earnings < self.bonus:
                    raise ValueError("Québec earnings overrides must include the full bonus")
        return self


class DeductionResponse(BaseModel):
    """Output of payroll deduction calculation."""

    # Per-period deductions
    federal_tax: Decimal
    provincial_tax: Decimal
    total_tax: Decimal

    cpp_total: Decimal
    cpp_base_portion: Decimal
    cpp2: Decimal
    ei_premium: Decimal
    qpp_total: Decimal = ZERO
    qpp_base_portion: Decimal = ZERO
    qpp2: Decimal = ZERO
    qpip_premium: Decimal = ZERO
    quebec_taxable_income: Optional[Decimal] = None
    federal_bonus_tax: Optional[Decimal] = None
    quebec_bonus_tax: Optional[Decimal] = None

    total_deductions: Decimal

    bonus_tax: Optional[Decimal] = None

    # Annual breakdown for transparency
    annual_taxable_income: Decimal   # A
    basic_federal_tax: Decimal       # T3
    annual_federal_tax: Decimal      # T1
    basic_provincial_tax: Decimal    # T4
    annual_provincial_tax: Decimal   # T2
