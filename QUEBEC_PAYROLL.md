# Québec payroll implementation and restart tracker

Target the engine's 2026 employee source deductions for Québec employment, across weekly, biweekly, semi-monthly and monthly pay. Use the existing calculator scope. Employer remittances, year-end slips, transfers between provinces and employee eligibility determinations are outside this per-pay engine.

## Resume here

- Base is main at c38f968. Work on feature/quebec-payroll. Read this file, run `git status --short --branch` and `git log -5 --oneline`, then inspect any uncommitted work before continuing the first unfinished step. Commit only task files.
- Existing unrelated work includes .gitignore, pyproject.toml and verify_ontario_payroll.py. Leave these and private payroll exports alone. The ignored CRA CSV cache is present locally.
- Current step is 6. The coordinator owns this tracker and records decisions, evidence, verification and unresolved gaps at checkpoints.

## Plan and acceptance gates

- [x] 1. Trace inputs, data and formulas. QC is absent from Province. CRA already supplies QPP, Québec EI, QPIP and federal abatement. The calculator assumes CPP and CRA provincial tables throughout.
- [x] 2. Create the feature branch and checkpoint this plan.
- [x] 3. Establish baseline tests, verify effective 2026 CRA T4127 and Revenu Québec TP-1015.F formulas, rates, rounding, claim rules and reference cases.
- [x] 4. Implement Québec income tax, QPP including second additional, reduced EI, QPIP and federal credits/abatement. Handle caps, YTD, overrides, bonus and separate tax rounding. Prevent unsupported inputs from silently returning incorrect amounts.
- [x] 5. Integrate Python, CLI, API, MCP, schema, province lists, table behavior and usage docs. Keep CRA-only downloads independent of QC.
- [ ] 6. Test independent expected amounts, low and high income, bracket and cap transitions, all pay periods, claims, bonus and cross-interface consistency. Reconcile totals to cents. Check non-QC regressions.
- [ ] 7. Record exact checks, remaining limits and final commit state. Never label an unverified comparison as a match.

## Evidence and handoff log

- Initial inspection complete. No changes to calculation code yet.
- Baseline at e9b2a92, after installing the optional API and MCP dependencies in .venv with mcp<2 (the repository imports FastMCP). 176 passed, 16 skipped for absent Ontario PDF reference data. Regenerated the ignored 2026 T4032ON reference JSON from official PDFs with PyMuPDF text extraction and the repository parser, 384 rows per table.
- [T4127 122nd edition](https://www.canada.ca/content/dam/cra-arc/formspubs/pub/t4127-jan/t4127-01-26e.pdf), pp. 14–19, 27–30. Check F5Q, K2Q, T1, differential bonus and caps. [T4032QC](https://www.canada.ca/content/dam/cra-arc/migration/cra-arc/tx/bsnss/tpcs/pyrll/t4032/2026/t4032-qc-1-26e.pdf) A-8 and A-9 give weekly federal withholding of $95.01 and $150.19.
- [TP-1015.F-V 2026-01](https://www.revenuquebec.ca/documents/en/formulaires/tp/TP-1015.F-V%282026-01%29.pdf) §§2.1, 3.1, 4.1 and appendices 1–3. Use regular remuneration and Method 2 for bonuses paid alongside wages. Both QPP components and QPIP have a one-cent minimum for positive deductions. Appendix 1 period 19 prints CSA $71.24. Appendix 3 inputs yield $71.23 by formula, with identical $438.32 withholding after the example's share credits. Follow the formula. Appendix 2 derives $676.49 tax on the bonus and supplies regular tax as an assumption.
- Provincial formula and fixtures implemented, 16 focused tests passed. Interface work in progress separately. Next integrate federal and contribution calculations and run end-to-end checks. The official sources above are sufficient if temporary PDF copies no longer exist.
- Core implemented with QC-specific history fields, independent earnings bases, separate Québec claims and additional tax, and a shared contribution calculation. Year and download directory now come from the same configuration as the loader. The CRA CSV list is restricted to CRA jurisdictions.
- Focused proof ran with `.venv/bin/python -m pytest payroll_calc/tests/test_quebec*.py -q` and passed 46 tests. T4032QC A-8 and A-9 match through annual and period tax. TP-1015.F-V Appendix 3 covers a full 26-pay year, Appendix 1 covers regular tax, Appendix 2 covers the derived $676.49 bonus and [TP-1015.TA-V](https://www.revenuquebec.ca/documents/en/formulaires/tp/TP-1015.TA-V%282026-01%29.pdf) covers QPIP exhaustion.
- Independent review found that previous bonus credits could affect regular federal tax. Fixed and added a regression. A separate 6,840-period contribution comparison passed. Reject positive YTD QPP2 without pensionable earnings. Remaining work is interface and usage documentation, full regression and final review.
- Integrated CLI, API, MCP and OpenAI schema with explicit QC inputs and outputs. CRA claim-code and provincial table endpoints explain why Québec uses separate claims. Federal table generation uses the employee calculation. README examples produce $772.52 weekly cash net and $150.19 federal withholding in the weekly QPP2 example.
- At 112193a the implementation passed the first full run including the local Ontario fixtures. All 21 cached CSVs matched the 2026 government downloads byte for byte. T4032QC chart 1 on A-4 exposed a shared boundary error. Federal rates change one cent above the stated threshold in every province. Added tests for all four edges, the high-income basic claim and loader/download consistency. Added validation for misspelled QC inputs. Re-run the full suite after these changes.
