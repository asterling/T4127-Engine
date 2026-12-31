"""MCP server for Canadian payroll deductions calculator.

Exposes T4127 Engine as tools for AI agents via the Model Context Protocol.
Works with Claude Desktop, VS Code, Cursor, and any MCP-compatible client.

Usage:
    python -m payroll_calc.mcp_server
    # or via entry point:
    t4127-mcp
"""

from decimal import Decimal
from typing import Optional

try:
    from mcp.server.mcpserver import MCPServer
except ModuleNotFoundError as exc:
    if exc.name != "mcp.server.mcpserver":
        raise
    from mcp.server.fastmcp import FastMCP as MCPServer  # MCP 1.x

from .api.serialization import period_deductions
from .calculator import calculate
from .config import Province, PayPeriod
from .data.loader import load_cra_data
from .models import DeductionRequest

# Load CRA rate data once at startup (~50ms)
_cra = load_cra_data()

PROVINCE_NAMES = {
    "AB": "Alberta",
    "BC": "British Columbia",
    "MB": "Manitoba",
    "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador",
    "NS": "Nova Scotia",
    "NT": "Northwest Territories",
    "NU": "Nunavut",
    "ON": "Ontario",
    "PE": "Prince Edward Island",
    "QC": "Quebec",
    "SK": "Saskatchewan",
    "YT": "Yukon",
}

server = MCPServer("T4127 Engine — Canadian Payroll Deductions Calculator")


def _to_decimal(value: Optional[float]) -> Optional[Decimal]:
    if value is None:
        return None
    return Decimal(str(value))


def _serialize_response(resp, province: Province) -> dict:
    """Convert DeductionResponse to a JSON-safe dict with string money values."""
    deductions = {
        **period_deductions(resp, province),
        "annual_taxable_income": str(resp.annual_taxable_income),
        "basic_federal_tax": str(resp.basic_federal_tax),
        "annual_federal_tax": str(resp.annual_federal_tax),
        "basic_provincial_tax": str(resp.basic_provincial_tax),
        "annual_provincial_tax": str(resp.annual_provincial_tax),
    }
    if province == Province.QC:
        deductions["quebec_taxable_income"] = str(resp.quebec_taxable_income)
    return deductions


@server.tool()
def calculate_payroll_deductions(
    gross_pay: float,
    province: str,
    pay_period: int,
    federal_claim_code: int = 1,
    provincial_claim_code: int = 1,
    bonus: float = 0,
    rpp_contributions: float = 0,
    union_dues: float = 0,
    prescribed_zone: float = 0,
    annual_deductions: float = 0,
    additional_tax: float = 0,
    ytd_cpp: float = 0,
    ytd_cpp2: float = 0,
    ytd_ei: float = 0,
    ytd_pensionable: float = 0,
    pensionable_earnings: Optional[float] = None,
    insurable_earnings: Optional[float] = None,
    dependants_for_reduction: float = 0,
    cpp_months: int = 12,
    quebec_claim_amount: Optional[float] = None,
    quebec_annual_deductions: float = 0,
    quebec_additional_tax: float = 0,
    ytd_qpp: float = 0,
    ytd_qpp2: float = 0,
    ytd_qpip: float = 0,
    qpip_insurable_earnings: Optional[float] = None,
    bonus_deductions: float = 0,
    ytd_bonuses: float = 0,
    ytd_bonus_deductions: float = 0,
) -> dict:
    """Calculate Canadian payroll deductions for a single pay period.

    Computes federal and provincial tax, EI and either CPP and CPP2 or
    Québec QPP, QPP2 and QPIP under CRA T4127 and Revenu Québec TP-1015.F-V.

    Args:
        gross_pay: Gross pay in CAD, excluding the bonus in QC
        province: Two-letter province code (AB, BC, MB, NB, NL, NS, NT, NU, ON, PE, QC, SK, YT)
        pay_period: Pay periods per year (52=weekly, 26=biweekly, 24=semi-monthly, 12=monthly)
        federal_claim_code: Federal TD1 claim code 0-10 (default 1 = basic personal amount)
        provincial_claim_code: Provincial TD1 code 0-10. QC accepts 0 (none) or 1 (basic or custom).
        bonus: Bonus or retroactive pay this period. QC requires separate regular pay in gross_pay
        rpp_contributions: RPP/RRSP contributions per period
        union_dues: Union dues per period
        prescribed_zone: Annual prescribed northern zone deduction
        annual_deductions: Other annual deductions authorized by CRA
        additional_tax: Extra tax per period requested on TD1
        ytd_cpp: Year-to-date CPP contributions (for mid-year cap calculations)
        ytd_cpp2: Year-to-date CPP2 contributions
        ytd_ei: Year-to-date EI premiums
        ytd_pensionable: Year-to-date pensionable earnings
        pensionable_earnings: Pensionable earnings for the period, including any QC bonus
        insurable_earnings: EI insurable earnings for the period, including any QC bonus
        dependants_for_reduction: Ontario only — dependant amount for tax reduction
        cpp_months: Months of CPP or QPP coverage, 1-12
        quebec_claim_amount: QC only, annual TP-1015.3-V line 10 claim amount overriding code 1
        quebec_annual_deductions: QC only, annual Québec deductions (J + J1)
        quebec_additional_tax: QC only, additional provincial tax per period
        ytd_qpp: QC only, year-to-date QPP contributions excluding QPP2
        ytd_qpp2: QC only, year-to-date QPP2 contributions
        ytd_qpip: QC only, year-to-date employee QPIP premiums
        qpip_insurable_earnings: QC only, QPIP earnings this period including any bonus
        bonus_deductions: QC only, deductions on this bonus only, excluding QPP
        ytd_bonuses: QC only, gross bonuses paid earlier this year
        ytd_bonus_deductions: QC only, deductions on prior bonuses including enhanced QPP

    Returns:
        Per-period deductions and annual breakdown, with monetary values as
        strings for exact decimal precision.
    """
    province_str = province.upper()
    try:
        prov = Province(province_str)
    except ValueError:
        valid = ", ".join(p.value for p in Province)
        return {"error": f"Unknown province '{province_str}'. Valid: {valid}"}

    try:
        pp = PayPeriod(pay_period)
    except ValueError:
        return {"error": f"Invalid pay period {pay_period}. Valid: 52, 26, 24, 12"}

    try:
        req = DeductionRequest(
            province=prov,
            pay_period=pp,
            gross_pay=Decimal(str(gross_pay)),
            federal_claim_code=federal_claim_code,
            provincial_claim_code=provincial_claim_code,
            bonus=Decimal(str(bonus)),
            rpp_contributions=Decimal(str(rpp_contributions)),
            union_dues=Decimal(str(union_dues)),
            prescribed_zone=Decimal(str(prescribed_zone)),
            annual_deductions=Decimal(str(annual_deductions)),
            additional_tax=Decimal(str(additional_tax)),
            ytd_cpp=Decimal(str(ytd_cpp)),
            ytd_cpp2=Decimal(str(ytd_cpp2)),
            ytd_ei=Decimal(str(ytd_ei)),
            ytd_pensionable=Decimal(str(ytd_pensionable)),
            pensionable_earnings=_to_decimal(pensionable_earnings),
            insurable_earnings=_to_decimal(insurable_earnings),
            dependants_for_reduction=Decimal(str(dependants_for_reduction)),
            cpp_months=cpp_months,
            quebec_claim_amount=_to_decimal(quebec_claim_amount),
            quebec_annual_deductions=Decimal(str(quebec_annual_deductions)),
            quebec_additional_tax=Decimal(str(quebec_additional_tax)),
            ytd_qpp=Decimal(str(ytd_qpp)),
            ytd_qpp2=Decimal(str(ytd_qpp2)),
            ytd_qpip=Decimal(str(ytd_qpip)),
            qpip_insurable_earnings=_to_decimal(qpip_insurable_earnings),
            bonus_deductions=Decimal(str(bonus_deductions)),
            ytd_bonuses=Decimal(str(ytd_bonuses)),
            ytd_bonus_deductions=Decimal(str(ytd_bonus_deductions)),
        )
    except ValueError as exc:
        return {"error": str(exc)}

    result = calculate(req, _cra)
    return _serialize_response(result, prov)


@server.tool()
def list_provinces() -> list[dict]:
    """List the Canadian provinces and territories supported by the calculator.

    Returns:
        List of dicts with 'code' and 'name' for each supported province.
    """
    return [{"code": p.value, "name": PROVINCE_NAMES[p.value]} for p in Province]


def main():
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
