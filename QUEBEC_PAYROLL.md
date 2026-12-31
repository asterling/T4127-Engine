# Québec payroll implementation and restart tracker

Target the engine's 2026 employee source deductions for Québec employment, across weekly, biweekly, semi-monthly and monthly pay. Use the existing calculator scope. Employer remittances, year-end slips, transfers between provinces and employee eligibility determinations are outside this per-pay engine.

## Resume here

- Base is main at c38f968. Work on feature/quebec-payroll. Read this file, run `git status --short --branch` and `git log -5 --oneline`, then inspect any uncommitted work before continuing the first unfinished step. Commit only task files.
- Existing unrelated work includes .gitignore, pyproject.toml and verify_ontario_payroll.py. Leave these and private payroll exports alone. The ignored CRA CSV cache is present locally.
- Current step is 3. The coordinator owns this tracker and records decisions, evidence, verification and unresolved gaps at checkpoints.

## Plan and acceptance gates

- [x] 1. Trace inputs, data and formulas. QC is absent from Province. CRA already supplies QPP, Québec EI, QPIP and federal abatement. The calculator assumes CPP and CRA provincial tables throughout.
- [x] 2. Create the feature branch and checkpoint this plan.
- [ ] 3. Establish baseline tests, verify effective 2026 CRA T4127 and Revenu Québec TP-1015.F formulas, rates, rounding, claim rules and reference cases.
- [ ] 4. Implement Québec income tax, QPP including second additional, reduced EI, QPIP and federal credits/abatement. Handle caps, YTD, overrides, bonus and separate tax rounding. Prevent unsupported inputs from silently returning incorrect amounts.
- [ ] 5. Integrate Python, CLI, API, MCP, schema, province lists, table behavior and usage docs. Keep CRA-only downloads independent of QC.
- [ ] 6. Test independent expected amounts, low and high income, bracket and cap transitions, all pay periods, claims, bonus and cross-interface consistency. Reconcile totals to cents. Check non-QC regressions.
- [ ] 7. Record exact checks, remaining limits and final commit state. Never label an unverified comparison as a match.

## Evidence and handoff log

- Initial inspection complete. No changes to calculation code yet.
