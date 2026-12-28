# P05 — Funding Strategy Lab & Excel Verifier

Independent Projects | Applied Financial Engineering, Treasury & Risk Management

## Start here

1. Open `Funding_Strategy_Lab.html` in Chrome/Edge/Firefox (offline, no server or installation).
2. Choose **แผนปลอดภัย** (Robust) or **แผนประหยัด** (Base only) and adjust the inputs. Results recalculate as you type.
3. Open `Funding_Optimization_Verifier.xlsx` in desktop Excel. Match the assumptions in Inputs and mode in Dashboard!C5.
4. On the web page open **ส่งออกและตรวจทานกับ Excel**. Click **คัดลอกแผน** and paste the four values at Model!C8. Click **คัดลอกค่าตรวจสอบ** and paste at Audit!C8.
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
- `test_ui_smoke.js`: Node-based DOM-stub smoke test for the embedded script (base/robust, live edits, infeasible, reset, invalid input). Run `node test_ui_smoke.js`.
- Excel formula results, all default scenario cash balances, missing-input and breach cases were recalculated and checked. The workbook XML passed archive/error and formula checks. The web app layout was also checked in headless desktop Chrome on Windows at desktop and mobile widths. Native desktop Excel Solver has not been run; the workbook includes the Solver setup.

## Data rule

Use synthetic or publicly accessible data only in this project and on GitHub. Do not include any employer's confidential figures, systems, risk limits, or internal structures. This project is an educational prototype, not a production treasury system, financial recommendation, or institutional certification.

## Version 2: multi-period funding and refinancing risk

Open `Funding_Strategy_Lab_V2.html`. V1 above is unchanged and still tested.

### Model

- Quarterly buckets, M0 to M24; the evaluation horizon is selectable. Each source has a tenor, draw window, coupon interval, outstanding limit, new-issue fee, rollover switch, rollover fee and committed flag. Repayment is a bullet at draw + tenor.
- A rollover re-borrows maturing principal from the same source. Refinancing short debt with a bond is a new bond draw in the bucket where the short debt matures.
- Each scenario has its own business cash flows and one market shock window: rollover %, new money available % (of the limit, per bucket) and a rate shift. Rollover and availability shocks do not touch committed sources; the rate shift applies to all new draws and rollovers. A source with rollover below 100% lends no new money in that bucket, so a failed rollover cannot be relabelled as a new issue.
- No future information: scenarios share the same decision until their observed cash flows or market conditions differ. A bucket's decision is taken after that bucket's data is seen.
- **Base** minimizes cost in the base scenario; the other scenarios then respond as well as they can from the point they diverge, and any shortfall is reported. **Robust** keeps every scenario at or above the buffer and minimizes the highest scenario cost, then the average cost. In V1 cost is the same in every scenario; in V2 it is not, because each scenario can react differently.
- If no plan works, the result names the scenarios that run short and shows the least-shortfall plan.

### Cost measures

- Horizon cost = upfront, rollover and refinancing fees + interest accrued within the horizon. A bond's full fee falls in the bucket of issue.
- Simple annualized = horizon cost / time-weighted principal. Effective annual = IRR of the borrowing cash flows, with remaining debt valued at principal + accrued interest at the horizon for every strategy.
- Principal and interest due after the horizon are listed by month.

### Example: THB 100 million, bond now (A) or 1-year loan then bond (B)

| THB million | A | B |
|---|---:|---:|
| First-year cost | 3.30 | 3.10 |
| Effective annual, first year | 3.31% | 3.10% |
| 24-month cost, base | 6.30 | 6.10 |
| 24-month cost, rates +1.5 points from M6 | 6.30 | 7.60 |
| Cash needed at M12 if refinancing fails | 3.00 | 102.70 |
| Bond matures | M36 | M48 |

### Default V2 benchmark, 24 months

| THB million | Base | Robust |
|---|---:|---:|
| Cost, base scenario | 32.017 | 38.433 |
| Highest scenario cost | 45.557 | 40.555 |
| Largest shortfall against buffer (rollover failure) | 122.375 | 0.000 |

Base's highest cost excludes the unfunded shortfall.

### Files and validation

- `engine_v2.js`, `scenario_v2.json`, `app_v2_template.html`: source. `python build_web.py` builds both pages.
- `test_reference_v2.py`: independent SciPy HiGHS formulation with separate variables per scenario. Reproduces the V1 benchmarks with the V2 engine, checks the example, and compares 120 random base/robust solves (92 feasible, 28 infeasible), replaying cash, limits, IRR and the no-future-information rule.
- `test_ui_smoke_v2.js`: page interactions with a DOM stub.
- `Funding_Optimization_Verifier_V2.xlsx`: paste the web export once at Web!A1 and read Audit. Generated by `build_excel_v2.py`. `test_excel_v2.py` ran 9 plans through desktop Excel and confirmed that 3 corrupted plans are rejected. The workbook verifies a plan and does not optimize; the model exceeds built-in Solver's 200 decision cells.

### Not modeled

Scenario probabilities, commitment fees on undrawn lines, prepayment or amortization, minimum deal sizes, floating-rate resets on existing debt, collateral, taxes, yield on cash, and liquidity between quarter ends.
