# Québec payroll implementation and restart tracker

Target the engine's 2026 employee source deductions for Québec employment, across weekly, biweekly, semi-monthly and monthly pay. Use the existing calculator scope. Employer remittances, year-end slips, transfers between provinces and employee eligibility determinations are outside this per-pay engine.

## Resume here

- Base is main at c38f968. Work on feature/quebec-payroll. Read this file, run `git status --short --branch` and `git log -5 --oneline`, then inspect any uncommitted work before continuing the first unfinished step. Commit only task files.
- Existing unrelated work includes .gitignore, pyproject.toml and verify_ontario_payroll.py. Leave these and private payroll exports alone. The ignored CRA CSV cache is present locally.
- All seven steps are complete. The last code checkpoint is 7fac1ab. The later documentation and evidence commits record verification. Work is local, with no publish or merge.

## Plan and acceptance gates

- [x] 1. Trace inputs, data and formulas. Originally QC was absent from Province and the calculator assumed CPP and CRA provincial tables. The existing data already supplied QPP, Québec EI, QPIP and federal abatement.
- [x] 2. Create the feature branch and checkpoint this plan.
- [x] 3. Establish baseline tests, verify effective 2026 CRA T4127 and Revenu Québec TP-1015.F formulas, rates, rounding, claim rules and reference cases.
- [x] 4. Implement Québec income tax, QPP including second additional, reduced EI, QPIP and federal credits/abatement. Handle caps, YTD, overrides, bonus and separate tax rounding. Prevent unsupported inputs from silently returning incorrect amounts.
- [x] 5. Integrate Python, CLI, API, MCP, schema, province lists, table behavior and usage docs. Keep CRA-only downloads independent of QC.
- [x] 6. Test independent expected amounts, low and high income, bracket and cap transitions, all pay periods, claims, bonus and cross-interface consistency. Reconcile totals to cents. Check non-QC regressions.
- [x] 7. Record exact checks, remaining limits and final commit state. Never label an unverified comparison as a match.

## Evidence and handoff log

- Baseline at e9b2a92, after installing the optional API and MCP dependencies in .venv with mcp<2 (the repository imports FastMCP). 176 passed, 16 skipped for absent Ontario PDF reference data. Regenerated the ignored 2026 T4032ON reference JSON from official PDFs with PyMuPDF text extraction and the repository parser, 384 rows per table.
- [T4127 122nd edition](https://www.canada.ca/content/dam/cra-arc/formspubs/pub/t4127-jan/t4127-01-26e.pdf), pp. 14–19, 27–30. Check F5Q, K2Q, T1, differential bonus and caps. [T4032QC](https://www.canada.ca/content/dam/cra-arc/migration/cra-arc/tx/bsnss/tpcs/pyrll/t4032/2026/t4032-qc-1-26e.pdf) A-8 and A-9 give weekly federal withholding of $95.01 and $150.19.
- [TP-1015.F-V 2026-01](https://www.revenuquebec.ca/documents/en/formulaires/tp/TP-1015.F-V%282026-01%29.pdf) §§2.1, 3.1, 4.1 and appendices 1–3. Use regular remuneration and Method 2 for bonuses paid alongside wages. Both QPP components and QPIP have a one-cent minimum for positive deductions. Appendix 1 period 19 prints CSA $71.24. Appendix 3 inputs yield $71.23 by formula, with identical $438.32 withholding after the example's share credits. Follow the formula. Appendix 2 derives $676.49 tax on the bonus and supplies regular tax as an assumption.
- At 74f40b1 the provincial formula and fixtures passed 16 focused tests. The official sources above are sufficient if temporary PDF copies no longer exist.
- Core implemented with QC-specific history fields, independent earnings bases, separate Québec claims and additional tax, and a shared contribution calculation. Year and download directory now come from the same configuration as the loader. The CRA CSV list is restricted to CRA jurisdictions.
- Focused proof ran with `.venv/bin/python -m pytest payroll_calc/tests/test_quebec*.py -q` and passed 46 tests. T4032QC A-8 and A-9 match through annual and period tax. TP-1015.F-V Appendix 3 covers a full 26-pay year, Appendix 1 covers regular tax, Appendix 2 covers the derived $676.49 bonus and [TP-1015.TA-V](https://www.revenuquebec.ca/documents/en/formulaires/tp/TP-1015.TA-V%282026-01%29.pdf) covers QPIP exhaustion.
- Independent review found that previous bonus credits could affect regular federal tax. Fixed and added a regression. A separate 6,840-period contribution comparison passed. Reject positive YTD QPP2 without pensionable earnings.
- Integrated CLI, API, MCP and OpenAI schema with explicit QC inputs and outputs. CRA claim-code and provincial table endpoints explain why Québec uses separate claims. Federal table generation uses the employee calculation. README examples produce $772.52 weekly cash net and $150.19 federal withholding in the weekly QPP2 example.
- After 112193a the combined working tree passed the first full run including the local Ontario fixtures. All 21 cached CSVs matched the 2026 government downloads byte for byte. T4032QC chart 1 on A-4 exposed a shared boundary error. Federal rates change one cent above the stated threshold in every province. Added tests for all four edges, the high-income basic claim and loader/download consistency. Added validation for misspelled QC inputs.

## Verification at 7fac1ab

- `.venv/bin/python -m pytest payroll_calc/tests -q` passed 92,237 tests with zero failures or skips. This includes 91,992 existing Ontario reference checks using their original tolerances, plus 52 focused Québec formula and engine tests with exact monetary assertions. Run just the latter with `.venv/bin/python -m pytest payroll_calc/tests/test_quebec*.py -q`.
- The full run used MCP 1.30.0. A second run of `test_mcp_server.py` passed all 74 tests with MCP 2.4.1. A separate five-case comparison across Python, CLI JSON, FastAPI and MCP agreed on every shared amount, including a bonus, the QPP2 cap, independent insurance bases and high income. Both README Québec examples ran as printed.
- `git diff --check c38f968..HEAD` passed. No extra runtime dependencies or changes to unrelated work.
- On a new checkout install the project with dev, api and mcp extras. Run `python -m payroll_calc.download_cra` for the configured year. For the exhaustive Ontario checks, run `python -m payroll_calc.tests.extract_pdf_reference` with pdftotext available before pytest. Government downloads and generated reference data are ignored by Git.

## Verification limits

- Compared with published 2026 formulas and worked examples. Live WebRAS and PDOC checks were performed separately below. T4032 and TP-1015.TI are lookup tables and can differ from exact-pay formulas.
- Appendix 2 supplies $154.89 as the employee's existing regular withholding. With the default claim the engine computes $154.61 for the current regular wages. Only the derived $676.49 bonus withholding is used as a reference for the bonus, not the combined amount.
- The public calculation covers regular wages and fully pensionable and insurable bonuses paid with them. It assumes a single Québec employer and complete user-supplied history. Separate bonus cheques, special exemptions, labour fund credits, cross-province transfers, employer costs and RL-1 filing remain outside scope. Revalidate against the new editions before changing tax years.

## Live verification on 2026-12-31

Checked the implementation at 3789dfa with synthetic values only. [Download the field-level results](quebec-verification-2026.csv). Each source row reports displayed CAD amounts. Blank cells mean unavailable or inapplicable. A positive delta means the external net was higher. Total minus components measures whether the source's displayed deductions add up to its displayed total.

### How to reproduce

- The existing [PDOC Selenium helper](payroll_calc/pdoc_query.py) opens Chrome, submits the salary wizard with a fixed date and basic claims, extracts the last currency value from each matching line and compares the result with Python. It omits QC, reads CPP fields, returns zero for absent labels and permits one cent of difference. Its success label cannot establish an exact Québec match. [The table tests](payroll_calc/tests/test_t4032_exhaustive.py) instead compare against downloaded Ontario PDF rows using tolerances.
- For this check, the calculator forms were driven directly in an incognito browser. Checked year, jurisdiction, frequency and gross on the results, read the employee amounts separately from rates and employer amounts, then compared with `calculate(DeductionRequest(...), load_cra_data())` using exact Decimal cents. No scraper or payroll code changed.
- For cases 1–4 draw one gross per frequency in order 52, 26, 24, 12 using one Python `Random(41272026)` instance and `randint(2400000 // P, 6800000 // P) / 100`. For cases 5–8 repeat with `Random(41272027)` and `randint(75000 // P + 1, 172000 // P)` for whole dollars. Actual inputs are in the CSV. Use the 2026 salary option, Québec employment, 12 pensionable months, no bonus, no exemptions, no voluntary deductions, federal $16,452 and Québec $18,952 basic claims. First period, no prior amounts. PDOC date 2026-01-15. WebRAS employer payroll $100,000, private sector, no reduced rate or exemption. Employer results are excluded.
- Case 9 reuses case 6 for pay 20 on 2026-10-08. YTD wages and pensionable earnings $71,611, QPP $4,350.43, QPP2 $0, QPIP $307.99 and EI $895.70. PDOC requires EI-insurable YTD capped at $68,900 and an empty field for zero QPP2. Reproduce locally with `python -m payroll_calc calculate --province QC --period 26 --gross 3769 --ytd-pensionable 71611 --ytd-qpp 4350.43 --ytd-qpp2 0 --ytd-ei 895.70 --ytd-qpip 307.99 --json`.

### Sources and results

| Calculator | Scope | Observed comparisons |
|---|---|---|
| [CRA PDOC](https://apps.cra-arc.gc.ca/ebci/rhpd/beta/entry/en) | Federal tax, QPP, QPP2 and EI | 36 of 36 exact. Its displayed net excludes Québec tax and QPIP. |
| [Revenu Québec WebRAS](https://www.revenuquebec.ca/en/online-services/tools/webras/) | Québec tax, QPP, QPP2 and QPIP | 34 of 36 exact. Two differences of $0.01. |
| [Impôt.net](https://www.impot.net/fr/entreprises/das/) | Both taxes, combined QPP, EI and QPIP | 43 of 45 components exact. Net matched in four cases. Displayed components differed from the displayed total by one cent in cases 1, 4, 6, 7 and 8. |
| [PaycheckGuru](https://paycheckguru.com/payroll-calculator/) | 2026 Québec annual salary, whole-dollar per-pay display | Cases 5–8. Net was $26.45 to $101.80 lower. Its displayed QPP differs substantially from the first-pay amount. Treat as an estimate. |
| [CalculConversion](https://www.calculconversion.com/calcul-salaire-brut-net-quebec.html) | 2026 salaried annual net divided by pay frequency | Cases 1–4. Net was $12.81 to $76.95 lower. Annual estimates are not payroll verification. |
| [PaymentEvolution](https://calc.paymentevolution.com/PayrollCalculator) | Payroll calculator | Results gated by email. No email submitted or result counted. |

Reconstructed full net uses PDOC federal tax and EI plus WebRAS Québec tax, QPP, QPP2 and QPIP. Seven of nine match exactly. Two differ by $0.01 each. The official checks overlap on QPP and QPP2. No single site reported this reconstructed net.

### Differences to retain for review

1. Case 7, $3,848 semi-monthly. WebRAS and Impôt.net show $488.85 Québec tax versus $488.84 in the engine. Using $60.42 for the workers' deduction and $37.02 for additional QPP gives $488.844733 before annual tax rounding. Retaining $1,450 ÷ 24 without rounding and keeping $37.02 gives $488.845367. That reproduces the difference but does not establish the calculators' internal method. Review the intermediate rounding policy before any change.
2. Case 8, $8,830 monthly. WebRAS shows $537.91 QPP. PDOC, Impôt.net and the engine show $537.92. TP-1015.F-V §3.1 truncates the exemption to $291.66, giving ($8,830 − $291.66) × 0.063 = $537.91542, which rounds to $537.92. Revenu Québec says its published formulas take precedence over WebRAS.
3. Case 9, the QPP2 transition. Impôt.net shows $418.86 federal tax versus $410.56 for PDOC and the engine. Both official tools confirm $128.87 QPP and $31.20 QPP2. Official combined net and engine net are $2,693.01. Impôt.net gives $2,684.71. The cause of its $8.30 variance is unverified.

These are sampled ordinary wages. The live checks do not establish results for bonuses, non-basic claims, transfers or every rate boundary.
