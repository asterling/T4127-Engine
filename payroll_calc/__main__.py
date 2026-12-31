"""CLI entry point: python -m payroll_calc or t4127 command."""

import argparse
import sys
from decimal import Decimal, InvalidOperation


def main():
    parser = argparse.ArgumentParser(
        prog="t4127",
        description="Canadian payroll deductions calculator (CRA T4127 and Revenu Québec TP-1015.F-V)",
    )
    sub = parser.add_subparsers(dest="command")

    # ── calculate ────────────────────────────────────────────────────
    calc = sub.add_parser("calculate", help="Calculate payroll deductions for a single pay period")
    calc.add_argument("--gross", required=True, help="Gross pay for the period (in QC, exclude the bonus)")
    calc.add_argument("--province", required=True, help="Province code: AB, BC, MB, NB, NL, NS, NT, NU, ON, PE, QC, SK, YT")
    calc.add_argument("--period", required=True, type=int, help="Pay periods per year: 52, 26, 24, or 12")
    calc.add_argument("--fed-cc", dest="federal_claim_code", type=int, default=1, help="Federal claim code 0-10 (default: 1)")
    calc.add_argument("--prov-cc", dest="provincial_claim_code", type=int, default=1, help="Provincial claim code 0-10 (QC: 0 none or 1 basic, default: 1)")
    calc.add_argument("--bonus", default="0", help="Bonus amount (QC requires regular pay in the same period)")
    calc.add_argument("--rpp", dest="rpp_contributions", default="0", help="RPP contributions per period (default: 0)")
    calc.add_argument("--union-dues", default="0", help="Union dues per period (default: 0)")
    calc.add_argument("--ytd-cpp", default="0", help="Year-to-date CPP contributions (default: 0)")
    calc.add_argument("--ytd-ei", default="0", help="Year-to-date EI premiums (default: 0)")
    calc.add_argument("--ytd-pensionable", default="0", help="Year-to-date pensionable earnings for CPP2 or QPP2")
    calc.add_argument("--pensionable-earnings", help="Pensionable earnings this period, including any QC bonus")
    calc.add_argument("--insurable-earnings", help="EI insurable earnings this period, including any QC bonus")
    calc.add_argument("--cpp-months", type=int, default=12, help="Months of CPP or QPP coverage (default: 12)")
    calc.add_argument("--additional-tax", default="0", help="Additional TD1 tax per period")
    calc.add_argument("--annual-deductions", default="0", help="Annual deductions authorized by CRA")
    calc.add_argument("--prescribed-zone", default="0", help="Annual prescribed zone deduction")
    qc = calc.add_argument_group("Québec only")
    qc.add_argument("--quebec-claim-amount", help="Annual TP-1015.3-V line 10 claim amount, overrides code 1")
    qc.add_argument("--quebec-annual-deductions", default="0", help="Annual Québec deductions (J + J1)")
    qc.add_argument("--quebec-additional-tax", default="0", help="Additional Québec tax per period")
    qc.add_argument("--ytd-qpp", default="0", help="Year-to-date QPP contributions, excluding QPP2")
    qc.add_argument("--ytd-qpp2", default="0", help="Year-to-date QPP2 contributions")
    qc.add_argument("--ytd-qpip", default="0", help="Year-to-date employee QPIP premiums")
    qc.add_argument("--qpip-insurable-earnings", help="QPIP earnings this period, including any bonus")
    qc.add_argument("--bonus-deductions", default="0", help="Deductions on this bonus only, excluding QPP")
    qc.add_argument("--ytd-bonuses", default="0", help="Gross bonuses paid earlier this year")
    qc.add_argument("--ytd-bonus-deductions", default="0", help="Deductions on prior bonuses, including enhanced QPP")
    calc.add_argument("--json", action="store_true", help="Output as JSON")

    # ── download ─────────────────────────────────────────────────────
    sub.add_parser("download", help="Download CRA rate data from canada.ca")

    # ── compare ──────────────────────────────────────────────────────
    cmp = sub.add_parser("compare", help="Compare against CRA's PDOC (requires Selenium + Chrome)")
    cmp.add_argument("gross", help="Gross pay")
    cmp.add_argument("province", help="Province code")
    cmp.add_argument("period", type=int, help="Pay periods per year")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    if args.command == "download":
        from .download_cra import download_all
        success = download_all()
        sys.exit(0 if success else 1)

    if args.command == "compare":
        if args.province.upper() == "QC":
            parser.error("PDOC cannot compare Québec provincial deductions. Use Revenu Québec's WebRAS.")
        from .pdoc_query import main as pdoc_main
        sys.argv = ["pdoc_query", "--compare", args.gross, args.province, str(args.period)]
        pdoc_main()
        return

    # ── calculate ────────────────────────────────────────────────────
    try:
        gross = Decimal(args.gross)
    except InvalidOperation:
        print(f"Error: invalid gross pay '{args.gross}'", file=sys.stderr)
        sys.exit(1)

    from .config import Province, PayPeriod
    from .models import DeductionRequest
    from .calculator import calculate
    from .data.loader import load_cra_data

    province_str = args.province.upper()
    try:
        province = Province(province_str)
    except ValueError:
        print(f"Error: unknown province '{province_str}'. Valid: {', '.join(p.value for p in Province)}", file=sys.stderr)
        sys.exit(1)

    try:
        pay_period = PayPeriod(args.period)
    except ValueError:
        print(f"Error: invalid pay period {args.period}. Valid: 52, 26, 24, 12", file=sys.stderr)
        sys.exit(1)

    # Argument destinations match the request model except the CLI controls below.
    options = {k: v for k, v in vars(args).items() if k not in {"command", "json", "gross", "province", "period"}}
    try:
        req = DeductionRequest(province=province, pay_period=pay_period, gross_pay=gross, **options)
    except ValueError as exc:
        parser.error(str(exc))

    result = calculate(req, load_cra_data())

    if args.json:
        import json
        from .api.serialization import period_deductions
        print(json.dumps(period_deductions(result, province), indent=2))
    else:
        other_deductions = Decimal(0)
        claim = str(req.provincial_claim_code)
        if province == Province.QC:
            gross += req.bonus
            other_deductions = req.rpp_contributions + req.union_dues + req.bonus_deductions
            if req.quebec_claim_amount is not None:
                claim = f"QC claim ${req.quebec_claim_amount:,.2f}"
        print(f"  Gross pay:        ${gross:>12,.2f}")
        print(f"  Province:          {province_str} ({pay_period.value}pp, CC{req.federal_claim_code}/{claim})")
        print()
        print(f"  Federal tax:      ${result.federal_tax:>12}")
        print(f"  Provincial tax:   ${result.provincial_tax:>12}")
        if province == Province.QC:
            print(f"  QPP:              ${result.qpp_total:>12}")
            if result.qpp2 > 0:
                print(f"  QPP2:             ${result.qpp2:>12}")
            print(f"  QPIP:             ${result.qpip_premium:>12}")
        else:
            print(f"  CPP:              ${result.cpp_total:>12}")
            if result.cpp2 > 0:
                print(f"  CPP2:             ${result.cpp2:>12}")
        print(f"  EI:               ${result.ei_premium:>12}")
        if province == Province.QC and result.bonus_tax is not None:
            print(f"  Federal bonus tax:${result.federal_bonus_tax:>12}")
            print(f"  Québec bonus tax: ${result.quebec_bonus_tax:>12}")
        elif result.bonus_tax and result.bonus_tax > 0:
            print(f"  Bonus tax:        ${result.bonus_tax:>12}")
        print(f"                    {'─' * 13}")
        print(f"  Total deductions: ${result.total_deductions:>12}")
        if other_deductions:
            print(f"  Other deductions: ${other_deductions:>12,.2f}")
        print(f"  Net pay:          ${gross - result.total_deductions - other_deductions:>12,.2f}")


if __name__ == "__main__":
    main()
