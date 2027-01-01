"""Québec employment income tax, TP-1015.F-V (2026-01), sections 2.1.1–2.1.2."""

from decimal import Decimal, ROUND_HALF_UP

from ..data.schema import QpipParams
from ..rounding import round_quebec_contribution, round_tax

ZERO = Decimal(0)
BASIC_PERSONAL_AMOUNT = Decimal("18952")


def calc_qpip_period(earnings: Decimal, qpip: QpipParams, ytd: Decimal) -> Decimal:
    """Employee premium on QPIP-eligible pay, TP-1015.F-V §4.1."""
    remaining = qpip.max_employee_premium - ytd
    return round_quebec_contribution(min(remaining, earnings * qpip.employee_rate))


def _rate_and_constant(income: Decimal) -> tuple[Decimal, Decimal]:
    """Return T and K. Each published upper threshold belongs to the lower bracket."""
    if income <= 54345:
        return Decimal("0.14"), ZERO
    if income <= 108680:
        return Decimal("0.19"), Decimal("2717")
    if income <= 132245:
        return Decimal("0.24"), Decimal("8151")
    return Decimal("0.2575"), Decimal("10465")


def calc_quebec_tax(
    P: int,
    gross_pay: Decimal,
    *,
    qpp_deduction: Decimal = ZERO,
    rpp_contributions: Decimal = ZERO,
    annual_deductions: Decimal = ZERO,
    claim_amount: Decimal = BASIC_PERSONAL_AMOUNT,
    additional_tax: Decimal = ZERO,
    bonus: Decimal = ZERO,
    bonus_qpp_deduction: Decimal = ZERO,
    prior_bonuses: Decimal = ZERO,
    prior_bonus_deductions: Decimal = ZERO,
    bonus_deductions: Decimal = ZERO,
    labour_fund_shares: Decimal = ZERO,
) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Return regular annual taxable income (I), annual tax (Y), period tax and bonus tax.

    Gross pay and RPP contributions exclude the bonus and its deductions. The
    additional QPP deduction is split into regular (CSA) and bonus (CSB)
    amounts before calling. Prior bonus deductions include accrued CSB1.
    Annual deductions are Québec's J + J1, adjusted for any mid-year changes.
    """
    # TP-1015.F-V appendices 1 and 2 use cents for H, CSA and CSB.
    workers_deduction = round_tax(min(Decimal("0.06") * gross_pay, Decimal("1450") / P))
    net_pay = gross_pay - rpp_contributions - workers_deduction - round_tax(qpp_deduction)
    annual_income = P * net_pay - annual_deductions
    taxable = max(ZERO, annual_income)

    rate, constant = _rate_and_constant(taxable)
    # TP-1015.3-V line 10 (E1 + E2) is rounded to the nearest dollar.
    claim = claim_amount.to_integral_value(rounding=ROUND_HALF_UP)
    annual_tax = round_tax(max(
        ZERO,
        rate * taxable - constant - Decimal("0.14") * claim
        - Decimal("0.15") * P * labour_fund_shares,
    ))
    period_tax = round_tax(annual_tax / P + additional_tax)

    bonus_tax = ZERO
    if bonus > ZERO:
        if P * gross_pay + prior_bonuses + bonus <= BASIC_PERSONAL_AMOUNT:
            bonus_tax = round_tax(Decimal("0.07") * bonus)
        else:
            # Method 2 adds both current and prior net bonuses before flooring I.
            net_bonus = bonus - bonus_deductions - round_tax(bonus_qpp_deduction)
            with_bonuses = annual_income + prior_bonuses - prior_bonus_deductions + net_bonus
            bonus_rate, _ = _rate_and_constant(max(ZERO, with_bonuses))
            bonus_tax = round_tax(max(ZERO, bonus_rate * net_bonus))

    return taxable, annual_tax, period_tax, bonus_tax
