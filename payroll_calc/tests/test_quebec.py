"""2026 Québec payroll. Official worked cases are checked to exact cents."""

from decimal import Decimal as D

import pytest
from pydantic import ValidationError

from payroll_calc.calculator import calculate, calculate_for_table
from payroll_calc.config import PayPeriod, Province
from payroll_calc.data.loader import load_cra_data
from payroll_calc.models import DeductionRequest


@pytest.fixture(scope="module")
def cra():
    return load_cra_data()


def pay(cra, gross, periods=52, **kwargs):
    result = calculate(DeductionRequest(
        province="QC", pay_period=periods, gross_pay=gross, **kwargs,
    ), cra)
    assert result.cpp_total == result.cpp_base_portion == result.cpp2 == 0
    assert result.total_tax == result.federal_tax + result.provincial_tax
    assert result.total_deductions == (
        result.total_tax + result.qpp_total + result.qpp2 + result.ei_premium
        + result.qpip_premium + (result.bonus_tax or 0)
    )
    return result


def test_t4032qc_a8_below_ympe(cra):
    r = pay(cra, 1300, rpp_contributions=80)
    assert (r.qpp_total, r.ei_premium, r.qpip_premium) == (D("77.66"), D("16.90"), D("5.59"))
    assert r.annual_taxable_income == D("62798.84")
    assert r.basic_federal_tax == D("5917.01")
    assert r.annual_federal_tax == D("4940.70")
    assert r.federal_tax == D("95.01")


def test_t4032qc_a9_above_ympe(cra):
    r = pay(cra, 1600, ytd_qpp="4479.30", ytd_qpp2=24, ytd_pensionable=75200, ytd_ei="895.70")
    assert r.qpp_total == r.ei_premium == 0
    assert (r.qpp2, r.qpip_premium) == (64, D("6.88"))
    assert r.annual_taxable_income == 79872
    assert r.basic_federal_tax == D("9353.29")
    assert r.annual_federal_tax == 7810
    assert r.federal_tax == D("150.19")


@pytest.mark.parametrize("periods,gross,expected", [
    (52, 1000, "67.65"), (26, 2722, "237.20"), (24, 3087, "279.45"), (12, 5809, "499.50"),
])
def test_t4032qc_federal_midpoints(cra, periods, gross, expected):
    # Individual table rows C-3, C-11, C-18 and C-25. CRA tables generally round to $0.05.
    r = pay(cra, gross, periods)
    assert r.federal_tax == D(expected)
    assert calculate_for_table(D(gross), periods, Province.QC, 1, 1, cra) == (r.federal_tax, r.provincial_tax)


def test_tp1015f_appendices_1_and_3_complete_year(cra):
    ytd = dict(ytd_pensionable=0, ytd_qpp=0, ytd_qpp2=0, ytd_ei=0, ytd_qpip=0)
    for period in range(1, 27):
        r = pay(cra, 4000, 26, rpp_contributions=200, quebec_claim_amount=21830, **ytd)
        assert r.qpp_total == (D("243.52") if period <= 18 else D("95.94") if period == 19 else 0)
        assert r.qpp2 == {19: 56, 20: 160, 21: 160, 22: 40}.get(period, 0)
        # Appendix 1 has no labour fund shares from period 22 onward.
        if period >= 22:
            assert r.provincial_tax == (D("481.76") if period == 22 else D("489.36"))
        ytd["ytd_pensionable"] += 4000
        ytd["ytd_qpp"] += r.qpp_total
        ytd["ytd_qpp2"] += r.qpp2
        ytd["ytd_ei"] += r.ei_premium
        ytd["ytd_qpip"] += r.qpip_premium
    assert ytd == dict(ytd_pensionable=104000, ytd_qpp=D("4479.30"), ytd_qpp2=416,
                       ytd_ei=D("895.70"), ytd_qpip=D("442.90"))


def test_tp1015f_appendix_2_retroactive_payment(cra):
    r = pay(cra, 1500, bonus=4000, rpp_contributions=100, bonus_deductions=400)
    assert r.qpp_total == D("342.26")
    assert r.quebec_taxable_income == D("70579.60")
    assert r.quebec_bonus_tax == D("676.49")
    assert r.bonus_tax == r.federal_bonus_tax + r.quebec_bonus_tax
    assert (r.ei_premium, r.qpip_premium) == (D("71.50"), D("23.65"))


def test_tp1015ta_qpip_example_1(cra):
    assert pay(cra, 2360).qpip_premium == D("10.15")
    assert pay(cra, 2360, ytd_qpip="436.45").qpip_premium == D("6.45")
    assert pay(cra, 2360, ytd_qpip="442.90").qpip_premium == 0


def test_minimum_penny_and_period_exemption(cra):
    assert pay(cra, "67.30").qpp_total == 0
    assert pay(cra, "67.31").qpp_total == D("0.01")
    r = pay(cra, "0.01", ytd_pensionable=74600, ytd_qpp="4479.30")
    assert r.qpp2 == r.qpip_premium == D("0.01")
    assert r.ei_premium == 0


@pytest.mark.parametrize("periods", list(PayPeriod))
def test_prorated_caps_do_not_recur(cra, periods):
    first = pay(cra, 20000, periods, cpp_months=2)
    assert first.qpp_total == D("746.55")
    assert first.qpp2 == D("69.33")
    second = pay(cra, 20000, periods, cpp_months=2, ytd_pensionable=20000,
                 ytd_qpp=first.qpp_total, ytd_qpp2=first.qpp2)
    assert second.qpp_total == second.qpp2 == 0


def test_annual_credit_retained_at_and_after_caps(cra):
    before = pay(cra, 1000, ytd_pensionable=84999, ytd_qpp="4479.29", ytd_qpp2="415.99",
                 ytd_ei="895.69", ytd_qpip="442.89")
    after = pay(cra, 1000, ytd_pensionable=85999, ytd_qpp="4479.30", ytd_qpp2=416,
                ytd_ei="895.70", ytd_qpip="442.90")
    assert before.qpp_total == before.qpp2 == before.ei_premium == before.qpip_premium == D("0.01")
    assert after.qpp_total == after.qpp2 == after.ei_premium == after.qpip_premium == 0
    # 14% of $52,000 less the BPA, employment amount and all three maximum credits.
    assert after.basic_federal_tax == D("4051.61")
    assert before.federal_tax == after.federal_tax


def test_contribution_bases_and_tax_deductions_are_independent(cra):
    normal = pay(cra, 1000)
    r = pay(cra, 1000, pensionable_earnings=0, insurable_earnings=100, qpip_insurable_earnings=200)
    assert (r.qpp_total, r.ei_premium, r.qpip_premium) == (0, D("1.30"), D("0.86"))
    federal_only = pay(cra, 1000, annual_deductions=100000, union_dues=10, additional_tax=5)
    assert federal_only.provincial_tax == normal.provincial_tax
    assert federal_only.federal_tax == 5
    qc_only = pay(cra, 1000, quebec_annual_deductions=100000, quebec_additional_tax=10)
    assert qc_only.federal_tax == normal.federal_tax
    assert qc_only.provincial_tax == 10
    assert pay(cra, 1000, provincial_claim_code=0) == pay(cra, 1000, quebec_claim_amount=0)


def test_bonus_rate_and_regular_credits_are_separate(cra):
    low = pay(cra, 50, bonus=100)
    assert (low.federal_bonus_tax, low.quebec_bonus_tax) == (10, 7)
    prior = pay(cra, 1000, ytd_bonuses=10000, ytd_bonus_deductions=99,
                ytd_pensionable=11000, ytd_qpp="688.76", ytd_ei=143, ytd_qpip="47.30")
    assert prior.federal_tax == pay(cra, 1000).federal_tax


@pytest.mark.parametrize("overrides", [
    dict(ytd_cpp=1), dict(ytd_cpp2=1), dict(ytd_qpp2=1), dict(provincial_claim_code=2),
    dict(provincial_claim_code=0, quebec_claim_amount=123), dict(ytd_qpip=-1),
    dict(qpip_insurable_earnings="0.001"), dict(gross_pay="1e40"), dict(gross_pay=0, bonus=200),
    dict(bonus=50, pensionable_earnings=20), dict(ytd_bonus_deductions=2, ytd_bonuses=1),
    dict(province="ON", ytd_qpp=25), dict(province="BC", quebec_claim_amount=0),
])
def test_invalid_combinations_fail_closed(overrides):
    with pytest.raises(ValidationError):
        DeductionRequest(**(dict(province="QC", pay_period=26, gross_pay=1000) | overrides))


@pytest.mark.parametrize("threshold,lower,upper", [
    (58523, "0.14", "0.205"), (117045, "0.205", "0.26"),
    (181440, "0.26", "0.29"), (258482, "0.29", "0.33"),
])
def test_t4032qc_chart_1_inclusive_upper_limits(cra, threshold, lower, upper):
    from payroll_calc.formulas.federal_tax import calc_t3

    def tax(income):
        return calc_t3(income, cra.federal.brackets, D(0), D(0))

    cent = D("0.01")
    assert tax(threshold) - tax(threshold - cent) == cent * D(lower)
    assert tax(threshold + 2 * cent) - tax(threshold + cent) == cent * D(upper)


def test_high_income_basic_federal_claim_is_reduced(cra):
    no_claim = pay(cra, 25000, 12, federal_claim_code=0)
    basic = pay(cra, 25000, 12)
    assert no_claim.basic_federal_tax - basic.basic_federal_tax == D("14829") * D("0.14")


def test_rate_download_uses_the_loaders_year_and_location(tmp_path, monkeypatch):
    from payroll_calc import download_cra
    from payroll_calc.config import CRA_DATA_PATH

    assert download_cra.CRA_DATA_PATH == CRA_DATA_PATH
    monkeypatch.setattr(download_cra, "CRA_DATA_PATH", tmp_path / "csvs")

    def copy_csv(url, dest):
        if dest.suffix == ".csv":
            assert url.endswith("/" + dest.name)
            dest.write_bytes((CRA_DATA_PATH / dest.name).read_bytes())
        return True

    monkeypatch.setattr(download_cra, "download_file", copy_csv)
    assert download_cra.download_all()
    assert pay(load_cra_data(tmp_path / "csvs"), 1000).total_deductions == D("227.48")
