"""Independent Québec tax checks against Revenu Québec TP-1015.F-V (2026-01)."""

from decimal import Decimal as D

import pytest

from payroll_calc.formulas.quebec import calc_quebec_tax


@pytest.mark.parametrize(
    "qpp_deduction,shares,income,annual,tax",
    [
        # Appendix 1, pp. 44–47. Use each published CSA as an input.
        ("38.65", 250, "96345.08", "11557.37", "444.51"),
        ("71.24", 250, "95497.74", "11396.37", "438.32"),
        ("160", 250, "93189.98", "10957.90", "421.46"),
        ("40", 0, "96309.98", "12525.70", "481.76"),
        ("0", 0, "97349.98", "12723.30", "489.36"),
    ],
)
def test_regular_pay_appendix_1(qpp_deduction, shares, income, annual, tax):
    assert calc_quebec_tax(
        26, D(4000), rpp_contributions=D(200), claim_amount=D(21830),
        qpp_deduction=D(qpp_deduction), labour_fund_shares=D(shares),
    ) == (D(income), D(annual), D(tax), D(0))


def test_retroactive_payment_appendix_2():
    # Appendix 2, p. 48, gives the regular withholding as a premise.
    # Its worked calculation covers only the tax on the retroactive payment.
    income, _, _, bonus_tax = calc_quebec_tax(
        52, D(1500), rpp_contributions=D(100), qpp_deduction=D("14.81645"),
        bonus=D(4000), bonus_deductions=D(400), bonus_qpp_deduction=D("39.51053"),
    )
    assert income == D("70579.60")
    assert bonus_tax == D("676.49")


@pytest.mark.parametrize(
    "income,annual,bonus_tax",
    [
        ("54345", "7608.30", "14.00"),
        ("54345.01", "7608.55", "19.00"),
        ("108680", "17932.20", "19.00"),
        ("108680.01", "17932.20", "24.00"),
        ("132245", "23587.80", "24.00"),
        ("132245.01", "23588.09", "25.75"),
    ],
)
def test_upper_threshold_is_inclusive(income, annual, bonus_tax):
    # Monthly $12,000 less $120.83 H annualizes to $142,550.04.
    deductions = D("142550.04") - D(income)
    assert calc_quebec_tax(
        12, D(12000), claim_amount=D(0), annual_deductions=deductions,
    )[:2] == (D(income), D(annual))
    # Place the Method 2 taxable income (including a $100 bonus) at the same edge.
    assert calc_quebec_tax(
        12, D(12000), annual_deductions=deductions + 100, bonus=D(100),
    )[3] == D(bonus_tax)


def test_workers_deduction_and_claim_rounding():
    income, annual, period, _ = calc_quebec_tax(52, D(400), claim_amount=D("18952.50"))
    assert income == D("19552.00")  # 6% workers' deduction below cap
    assert annual == D("83.86")  # 14% of (19,552 - 18,953)
    assert period == D("1.61")
    assert calc_quebec_tax(52, D(400), claim_amount=D("18952.49"))[1] == D("84.00")


def test_zero_floor_preserves_additional_withholding():
    assert calc_quebec_tax(
        26, D(100), annual_deductions=D(3000), additional_tax=D("15.66"),
    ) == (D(0), D(0), D("15.66"), D(0))


def test_seven_percent_uses_gross_annual_remuneration():
    assert calc_quebec_tax(12, D(1500), prior_bonuses=D(52), bonus=D(900))[3] == D("63.00")
    assert calc_quebec_tax(
        12, D(1500), prior_bonuses=D("52.01"), prior_bonus_deductions=D(10),
        bonus=D(900), bonus_qpp_deduction=D(5),
    )[3] == D("125.30")


def test_method_2_adds_net_prior_bonuses_only_for_rate():
    # $52,550.04 regular taxable + $1,000 current + $800 prior reaches 19%.
    assert calc_quebec_tax(12, D(4500), bonus=D(1000), prior_bonuses=D(800))[3] == D(190)
    assert calc_quebec_tax(
        12, D(4500), bonus=D(1000), prior_bonuses=D(800), prior_bonus_deductions=D(10),
    )[3] == D(140)
