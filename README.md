# P05 — Funding Strategy Lab & Excel Verifier

Independent Projects | Applied Financial Engineering, Treasury & Risk Management

## Start here

1. Open `Funding_Strategy_Lab.html` in Chrome/Edge/Firefox (offline, no server or installation).
2. Select **Base only** or **Robust**, adjust the inputs and click **Optimize**.
3. Open `Funding_Optimization_Verifier.xlsx` in desktop Excel. Match the assumptions in Inputs and mode in Dashboard!C5.
4. Click **Copy plan for Excel** on the web page and paste the four values at Model!C8. Click **Copy audit values** and paste at Audit!C8.
5. Review Dashboard!C6 (FEASIBLE or BREACH), Model's dated cash flows, and Audit. If using Excel independently, follow START.HERE to configure the Simplex LP Solver add-in. The workbook recalculates a plan but does not automatically re-optimize.

## Model and assumptions

- THB million, 0/3/6/9/12 months, fixed schedule.
- Shared decision vector = gross CP, bank loan, fixed-rate bond, committed M6 term loan. Each has a continuous unconditional minimum/maximum draw. No discrete issue-size constraint.
- All upfront fees are charged at draw. CP and bank loan pay principal and simple accrued interest at M3 and M12 respectively. Fixed-rate bond pays its first annual coupon at M12 and matures at M36. The M6 loan matures at M18, so there is no repayment in the horizon.
- Twelve-month funding cost = upfront fees + interest accrued within the 12-month horizon, not lifetime cost or annualized funding spread.
- End-of-bucket cash = opening cash + cumulative business net cash flow + cumulative financing net cash flow. Cash must be at least the specified buffer in M0, M3, M6, M9 and M12.
- Base uses the base cash flows. Robust uses a single shared plan that satisfies all three scenarios; the lowest cumulative unfunded balance at each bucket is sufficient to enforce all scenario constraints. This is scenario-based robust optimization, not stochastic optimization.
- Linear optimization: the small four-variable JavaScript solver enumerates vertices from active linear constraints, checks feasibility and minimizes the objective. The independent reference uses SciPy HiGHS.
- Fixed funding access at stated times is assumed; no rollover is assumed. No cash reinvestment yield, NCR, capital, collateral, funding concentration, floating rate changes, daily liquidity, taxes, or post-M12 repayment constraints. Outstanding principal is explicitly reported.

## Default benchmark

| Metric (THB million) | Base | Robust |
|---|---:|---:|
| Gross CP | 79.562406763 | 79.562406763 |
| Gross bank loan | 229.017885685 | 128.710928286 |
| Gross bond | 493.287713392 | 593.795888359 |
| Gross committed M6 loan | 0.000000000 | 30.030030030 |
| 12M cost | 23.287713392 | 24.313906377 |
| Gross funding | 801.868005839 | 832.099253437 |
| Worst headroom across all three scenarios | -130.000000000 | 0.000000000 |
| Principal outstanding M12 | 493.287713392 | 623.825918389 |

Headroom = cash balance minus required buffer. Base combined-stress M12 cash = -30, headroom = -130; robust combined-stress M12 cash = 100, headroom = 0. Robust cost premium = 1.026192985 million over 12 months. This is a demonstration rather than a recommendation; a zero headroom at the stated minimum buffer is an active constraint.

## Files / validation

- `Funding_Strategy_Lab.html`: standalone web app (all CSS/data/engine embedded).
- `Funding_Optimization_Verifier.xlsx`: editable assumptions, formulas and audit.
- `scenario.json`: synthetic default input.
- `engine.js`, `app_template.html`: source; use `python build_web.py` to regenerate HTML.
- `test_reference.py`: independently formulates the LP using SciPy; 44 base/robust parity cases passed, including infeasible cases. Run with Python, NumPy, SciPy and Node.js.
- `test_ui_smoke.js`: Node-based DOM-stub smoke test for the embedded script (base/robust, infeasible, reset, missing input). Run `node test_ui_smoke.js`.
- Excel formula results, all default scenario cash balances, missing-input and breach cases were recalculated and checked. The workbook XML passed archive/error and formula checks. The web app was also checked in headless desktop Chrome on Windows (base/robust, edited input, infeasible, reset, missing input, clipboard copy with its fallback prompt, and CSV export). Native desktop Excel Solver has not been run; the workbook includes the Solver setup.

## Data rule

Use synthetic or publicly accessible data only in this project and on GitHub. Do not include any employer's confidential figures, systems, risk limits, or internal structures. This project is an educational prototype, not a production treasury system, financial recommendation, or institutional certification.
