"""Tax credit calculations (K1-K4, K1P-K5P).

From T4127 Steps 2-5.
"""

from decimal import Decimal
from typing import Optional

from ..data.schema import CraData, CppParams, EiParams, ClaimCode
from ..models import DeductionRequest
from ..rounding import round_tax, round_quebec_contribution

ZERO = Decimal(0)


def get_claim_code(codes: list[ClaimCode], code: int) -> ClaimCode:
    """Look up a claim code by number."""
    for cc in codes:
        if cc.code == code:
            return cc
    raise ValueError(f"Invalid claim code: {code}")


def calc_k1(federal_claim_code: ClaimCode) -> Decimal:
    """Federal non-refundable personal tax credit. Pre-computed in CSV."""
    return federal_claim_code.k1


def calc_k2(
    C: Decimal,
    EI: Decimal,
    P: int,
    cpp: CppParams,
    ei: EiParams,
    PM: int = 12,
) -> Decimal:
    """Federal CPP/EI tax credit.

    K2 = 0.14 × (annualized CPP base portion + annualized EI)
    Capped at maximum annual amounts.
    """
    R1 = Decimal("0.14")  # lowest federal rate
    p = Decimal(P)
    pm = Decimal(PM)

    # Annualized CPP base portion: P × C × (base_rate / total_rate)
    # Capped at max_base × (PM/12)
    cpp_base_annual = min(
        p * C * (cpp.base_rate / cpp.total_rate),
        cpp.max_base * (pm / Decimal(12)),
    )

    # Annualized EI: P × EI, capped at max premium
    ei_annual = min(p * EI, ei.max_employee_premium)

    return R1 * cpp_base_annual + R1 * ei_annual


def calc_k4(A: Decimal, cea: Decimal) -> Decimal:
    """Federal Canada Employment Amount credit.

    K4 = 0.14 × min(A, CEA)
    """
    R1 = Decimal("0.14")
    return R1 * min(A, cea)


def calc_k1p(provincial_claim_code: ClaimCode) -> Decimal:
    """Provincial non-refundable personal tax credit. Pre-computed in CSV."""
    return provincial_claim_code.k1


def calc_k2p(
    C: Decimal,
    EI: Decimal,
    P: int,
    lowest_prov_rate: Decimal,
    cpp: CppParams,
    ei: EiParams,
    PM: int = 12,
) -> Decimal:
    """Provincial CPP/EI tax credit.

    Same as K2 but using the province's lowest tax rate.
    """
    p = Decimal(P)
    pm = Decimal(PM)

    cpp_base_annual = min(
        p * C * (cpp.base_rate / cpp.total_rate),
        cpp.max_base * (pm / Decimal(12)),
    )
    ei_annual = min(p * EI, ei.max_employee_premium)

    return lowest_prov_rate * cpp_base_annual + lowest_prov_rate * ei_annual


def calc_k4p_yukon(A: Decimal, cea: Decimal) -> Decimal:
    """Yukon Canada Employment Amount credit.

    K4P = 0.064 × min(A, CEA)
    """
    return Decimal("0.064") * min(A, cea)


def calc_k5p_alberta(k1p: Decimal, k2p: Decimal) -> Decimal:
    """Alberta supplemental non-refundable tax credit.

    K5P = max(0, (K1P + K2P - $4,896) × 0.25)
    """
    return max(ZERO, (k1p + k2p - Decimal("4896")) * Decimal("0.25"))


def calc_k2q(
    req: DeductionRequest,
    cra: CraData,
    regular_qpp: Decimal,
    regular_ei: Decimal,
    regular_eligible: Decimal,
    *,
    prior_bonuses: Decimal = ZERO,
    bonus: Decimal = ZERO,
    bonus_qpp: Decimal = ZERO,
    bonus_ei: Decimal = ZERO,
) -> Decimal:
    """T4127 pp. 15–19. Annualize regular pay and count bonus premiums once.

    Retain the annual credit on and after the pay that reaches each cap.
    QPP2 and the first additional QPP amount are deductions, not credits.
    """
    qpp, ei, qpip = cra.qpp, cra.ei_qc, cra.qpip
    P = req.pay_period.value
    ratio = qpp.base_rate / qpp.total_rate
    max_base = qpp.max_base * req.cpp_months / 12
    if req.ytd_qpp + regular_qpp + bonus_qpp >= round_tax(qpp.max_total * req.cpp_months / 12):
        base = max_base
    else:
        projected = P * round_tax(regular_qpp * ratio) + prior_bonuses * qpp.base_rate + bonus_qpp * ratio
        base = min(max_base, max(req.ytd_qpp * ratio, projected))

    if req.ytd_ei + regular_ei + bonus_ei >= ei.max_employee_premium:
        employment = ei.max_employee_premium
    else:
        projected = P * regular_ei + prior_bonuses * ei.employee_rate + bonus_ei
        employment = min(ei.max_employee_premium, max(req.ytd_ei, projected))

    # K2Q uses eligible earnings times the rate before premium rounding.
    if req.ytd_qpip + round_quebec_contribution((regular_eligible + bonus) * qpip.employee_rate) >= qpip.max_employee_premium:
        parental = qpip.max_employee_premium
    else:
        projected = (P * regular_eligible + prior_bonuses + bonus) * qpip.employee_rate
        parental = min(qpip.max_employee_premium, max(req.ytd_qpip, projected))

    return round_tax(cra.federal.brackets[0].rate * (base + employment + parental))
