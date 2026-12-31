"""Compact per-period JSON shared by the CLI and MCP tools."""

from ..config import Province
from ..models import DeductionResponse


def period_deductions(resp: DeductionResponse, province: Province) -> dict[str, str | None]:
    """Keep the original CPP keys and report Québec premiums separately."""
    deductions = {
        "federal_tax": str(resp.federal_tax),
        "provincial_tax": str(resp.provincial_tax),
        "total_tax": str(resp.total_tax),
        "cpp": str(resp.cpp_total),
        "cpp2": str(resp.cpp2),
        "ei": str(resp.ei_premium),
        "total_deductions": str(resp.total_deductions),
        "bonus_tax": str(resp.bonus_tax) if resp.bonus_tax is not None else None,
    }
    if province == Province.QC:
        deductions.update(qpp=str(resp.qpp_total), qpp2=str(resp.qpp2), qpip=str(resp.qpip_premium))
        if resp.bonus_tax is not None:
            deductions.update(federal_bonus_tax=str(resp.federal_bonus_tax), quebec_bonus_tax=str(resp.quebec_bonus_tax))
    return deductions
