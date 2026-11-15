# RESULTS — registry of every number and figure in the report

Each row links a reported value to the command that produces it. When a re-run changes a value,
update the row and set *Report* to `STALE` until the human has updated Overleaf.
*Verified* = the date at which the command was last run and the value matched.

**2026-11-15: `results/` was cleared and reorganised** as `results/<question>/<model>/<day>/` (e.g. `results/Q1/C/d1/`).
Only the user generates results (AGENTS.md rule 16). The values below come from runs before the clearing; a row
counts as re-verified once the user's new run reproduces it. Figures now name the models in plain words.
**Re-verified by the user's runs after the reorganisation and the exact-bill change (2026-11-15 23:07):** `question1_community` (C: 372.16 DKK, grid bill 179.00, payments 342.77, budget 163.77, 1832/2216) and `question2_dp` (DP = C to 1.7e-13 DKK, prices = C's, 3 of 16 IR, shortfall 149.92, 220 indifferent member-hours, 8512/6912, 2960 pairs). New metric for DP: the bill rebuilt from the net demand is 179.00 DKK, equal to the model's bill, and the budget against it is 163.77 DKK (C's rent); no hour imports and exports at once. `validate_q1` and `validate_q2` pass (incl. the new `Q2-BB-real-bill`: +5.5e-08 DKK). `question2_dp_bb` with the exact bill (D21) reproduces the old DP^BB numbers exactly (H-exact confirmed on the base case); its rows below are re-verified. Still to run: `question2_compare`, then `question2_sweep_cap`.
**Open:** `question2_sweep_cap` has not been run yet (R-Q2-029).
**2026-11-15, exact grid bill under budget balance (D21):** every DP^BB, DP^BB,IR and DP^BB,IR-fee row below was produced before the fix and must be re-verified by the user's runs of `question2_dp_bb`, `validate_q2` and `question2_compare` (expected: within 0.02 DKK, H-exact in PLAN.md). Q1 and DP rows are not affected.

**Q2 formulation caveat (R-Q2-033/R-Q2-034):** the current BB variants admit artificial penalties below the cap
and simultaneous shared-meter import/export. Member KKT residuals do not detect these upper-level billing errors.
With the registered C base dispatch/prices held fixed, receipts of 342.766445 DKK and a physical grid bill of
179.000150 DKK can be made to appear budget balanced by either 16.583929 kWh of false penalised excess or
16.214485 kWh of simultaneous exchange. These are feasibility counterexamples, not new optimal experiment results.
Existing BB/IR numerical conclusions require an audit against the physical bill and re-verification after the
formulation is corrected; the counterexamples do not establish that a previously recorded optimum used either route.

## Commands

| ID | Command | Produces |
|---|---|---|
| E-Q1-R | `python main.py --question question1_base` | R: member table + community summary |
| E-Q1-I | `python main.py --question question1_individual` | I: member table + community summary |
| E-Q1-C | `python main.py --question question1_community` | C: member table, settlement, manager budget |
| E-Q1-CMP | `python main.py --question question1_compare [--visuals]` | R vs I vs C: Table 5 and settlement totals (`Q1/compare/<day>/summary.csv`), member costs, IR flags and the slope × asset matrix (`members.csv`, console) |
| E-Q1-SWB | `python main.py --question question1_sweep_discount [--visuals]` | β sweep (0–1), R/I/C |
| E-Q1-SWF | `python main.py --question question1_sweep_cap [--visuals]` | cap factor f sweep (0.8–7), R/I/C |
| E-Q1-SWA | `python main.py --question question1_sweep_penalty [--visuals]` | penalty α sweep (0.25–20), R/I/C |
| E-Q1-VAL | `python main.py --question validate_q1` | C^R-limit = R, total and per member |
| E-Q2-DP | `python main.py --question question2_dp` | DP: cost vs C, prices vs C's prices, IR vs R, indifferent member-hours |
| E-Q2-BB | `python main.py --question question2_dp_bb` | DP^BB: the same + zero budget (≈ 1.5 min) |
| E-Q2-IR | `python main.py --question question2_dp_bb_ir` | DP^BB,IR (hard IR vs R): a solution, or "no solution" (600 s) |
| E-Q2-IRS | `python main.py --question question2_dp_bb_ir_soft` | **STALE / removed:** superseded by E-Q2-FEE |
| E-Q2-FEE | `python main.py --question question2_dp_bb_ir_fee` | DP^BB,IR-fee: the fixed daily fee of every member and IR after the fees |
| E-Q2-CMP | `python main.py --question question2_compare [--visuals]` | The pricing steps against R, I and C: `Q2/compare/<day>/summary.csv`, `members.csv`, `member_benefits.png` (≈ 15 min). Members not worse off and their shortfall are counted after the fees for the fee step |
| E-Q2-SWF | `python main.py --question question2_sweep_cap [--visuals]` | The pricing steps along the cap factor f: `Q2/sweeps/<day>/cap.csv`, `cap.png` (≈ 1 h); not run yet |
| E-Q2-VAL | `python main.py --question validate_q2` | DP = C, C's prices reproduce C, KKT residuals of DP and DP^BB, DP^BB's budget against the bill rebuilt from the net demand (≈ 6 min) |

Model runs save `summary.csv`, `members.csv` and `hourly.csv` to `results/<question>/<model>/<day>/` (Q2 also `indifferent_hours.csv`).

Several schedules are optimal in R, I and C; costs are unique, flows are not. The reported schedule is the one
Gurobi returns (DECISIONS D13). Since 2026-11-15 no tie-break solve selects among them.

## Q1 base case (d1, base community)

| Quantity | Value | Source | Report | Verified |
|---|---|---|---|---|
| R total economic cost | 398.24 DKK | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-15 |
| R daily gross imports | 173.39 kWh | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-15 |
| R peak import | 27.60 kW | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-15 |
| R hours above cap / energy above cap | 9 h (hours 4 and 8–15) / 66.70 kWh, max 18.21 kW. Not unique: R's optimal schedules range from about 66.3 to 66.7 kWh | E-Q1-R | §1.1.3, Tab. 5 (matches the report again) | 2026-11-15 |
| R cost C4 / C4_PVB / C1_B | 27.10 / 22.85 / 25.53 DKK | E-Q1-R, E-Q1-CMP (members) | §1.1.3, §1.2.3 | 2026-11-15 |
| Daily consumption of every member | 16.17 kWh | E-Q1-CMP (scalars) | §1.1.3 | 2026-11-15 |
| I total cost | 480.13 DKK | E-Q1-I | §1.2.3, Tab. 5 | 2026-11-15 |
| I daily imports / peak / above cap | 167.54 kWh / 11.08 kW / 4.29 kWh (3 h) | E-Q1-I | §1.2.3, Tab. 5 | 2026-11-15 |
| I cost C1_B / C4 (C4 discomfort) | 21.68 / 50.35 (21.26) DKK | E-Q1-I | §1.2.3 | 2026-11-04 |
| C total economic cost | 372.16 DKK | E-Q1-C | §1.3.3, Tab. 5 | 2026-11-15 |
| C local cost / grid bill | 193.16 / 179.00 DKK | E-Q1-C | §1.3.3 | 2026-11-15 |
| C net member payments / manager surplus | 342.77 / 163.77 DKK | E-Q1-C | §1.3.3 | 2026-11-15 |
| C imports / peak / above cap | 180.08 kWh / 9.39 kW / 0.00 kWh | E-Q1-C | §1.3.3, Tab. 5 | 2026-11-15 |
| C hours the shared cap binds | 18 of 24 h | E-Q1-C, E-Q1-CMP (scalars) | not yet | 2026-11-15 |
| I individual caps binding (member-hours / hours with ≥1 member at its cap) | 276 of 384 / 21 of 24 h | E-Q1-I | not yet | 2026-11-04 |
| I hours with aggregate import at/above the community cap (comparison only) | 11 h | E-Q1-I | not yet | 2026-11-15 |
| C saving vs R / vs I | 26.08 DKK (6.55 %) / 107.97 DKK | E-Q1-CMP (scalars) | §1.4 | 2026-11-15 |
| Combined settled cost of the members under C | 535.93 DKK | E-Q1-CMP (scalars) | §1.3.3 | 2026-11-15 |
| Manager budget = congestion rent Σ cap·μ | 163.77 = 163.77 DKK | E-Q1-CMP (scalars, rent) | not yet | 2026-11-15 |
| IR vs R / vs I / both | 3 / 8 / 3 members (both: C1_PV, C1_PVB, C2_PVB) | E-Q1-CMP (members) | §1.3.3 | 2026-11-15 |
| Benefit vs R by slope (rows 0.25→2) × asset (none, PV, battery, PV+bat) | 0.25: −13.56, +2.13, −9.33, +6.49; 0.5: −16.18, −0.52, −12.06, +3.62; 1: −21.16, −5.52, −17.06, −1.38; 2: −23.16, −7.52, −19.06, −3.38 DKK | E-Q1-CMP (matrix) | not yet | 2026-11-04 |
| Benefit vs I by slope × asset (same layout) | 0.25: −8.55, +2.92, −13.18, +6.25; 0.5: −8.87, +1.39, −13.76, +3.97; 1: −8.55, −0.42, −14.59, +0.43; 2: +0.08, +3.97, −8.25, +1.36 DKK | E-Q1-CMP (matrix) | not yet | 2026-11-04 |
| Rent in hour 11 / hours with rent | 39.30 DKK / 18 h | E-Q1-CMP (rent) | not yet | 2026-11-04 |
| C internal price range / max cap dual | λ from 1.41 to 5.41 DKK/kWh / max μ = 4.185 DKK/kW (hour 11) | E-Q1-C (hourly) | report rewrite 2026-11-08 | 2026-11-08 |
| Individual caps κ_n·P̄ (PV owners / others) | ≈ 0.18–0.19 kW / ≈ 0.98–1.00 kW | contract file (individual caps, d1) | report rewrite 2026-11-08 | 2026-11-08 |
| Discomfort by slope class (0.25, 0.5, 1, 2), DKK — R / I / C | 3.62, 0.06, 0, 0 / 7.98, 14.20, 28.28, 56.57 / 14.02, 22.21, 10.32, 0.84 (one optimal schedule; totals are unique) | E-Q1-R/I/C (members) | report rewrite 2026-11-08 | 2026-11-08 |
| DSO tariff + penalty revenue R / I / C (base) | 93.88 / 64.73 / 24.70 DKK | E-Q1-SW* (base row) | report rewrite 2026-11-08 | 2026-11-15 |
| Model size R / I / C (variables / constraints), solve time | 2504/2528, 3272/3296, 1832/2216; each < 0.1 s | E-Q1-SWF (base row) | appendix: **STALE** (was 2528/2553, 3272/3297, 1832/2217) | 2026-11-15 |

## Q1 sensitivity study (base, d1)

Break-evens are read from the grid (D11): `value` is the linear interpolation of value_vs_R = 0 between the two grid
points `lower` and `upper`; "meets the cap" is given as the bracket of grid points. Write them with ≈. The report's
§1.5 is not written yet, so no report number is stale.

| Quantity | Value | Source | Report | Verified |
|---|---|---|---|---|
| C = R break-even in β / I vs R in β | β* ≈ 0.48 (between 0.45 and 0.50) / I never pays on the grid (458.05 DKK at β = 1, vs R 398.24) | E-Q1-SWB (breakeven, table) | not yet | 2026-11-15 |
| C imports / exports, β = 0 → 0.95 | 165.42 kWh / 12.00 kWh at β = 0. At β = 1 the tariffs are zero, so simultaneous import and export is free and C's gross flows are not unique (225.36 / 64.47 kWh; costs unaffected) | E-Q1-SWB (table) | not yet | 2026-11-15 |
| Peak and exceedance in β (C / I) | 9.39 kW, 0 kWh / 11.08 kW, 4.29 kWh at every β | E-Q1-SWB (table) | not yet | 2026-11-15 |
| C = R / I = R break-even in f | ≈ 1.14 (between 1.12 and 1.14) / ≈ 1.85 (between 1.80 and 1.85) | E-Q1-SWF (breakeven) | not yet | 2026-11-15 |
| C meets the cap / I meets the cap | from f between 0.88 and 0.90 (at f = 0.88 C still exceeds by 0.05 kWh) / from f between 2.25 and 2.5 | E-Q1-SWF (breakeven, table) | not yet | 2026-11-15 |
| C exceedance at f = 0.86 / 0.80 | 3.52 / 13.92 kWh | E-Q1-SWF (table) | not yet | 2026-11-15 |
| C cap no longer binds (zero rent) | from f = 6.0 on the grid; cost there = no-cap cost 302.91 DKK | E-Q1-SWF (table) | not yet | 2026-11-15 |
| C peak above R's peak | from f = 4 (28.89 kW vs 27.60; 36.12 kW at f = 5) | E-Q1-SWF (table) | not yet | 2026-11-15 |
| Members IR vs R under C along f; budget when C exceeds | 3 (f = 1.3) → 16 (f ≥ 2.25); 964 DKK at f = 0.88, 1135 at f = 0.8 | E-Q1-SWF (table) | not yet | 2026-11-15 |
| C meets the cap / I = R break-even in α | from α between 4.3 and 4.5 / I pays only below α ≈ 1.50 (between 1.25 and 1.5) | E-Q1-SWA (breakeven) | not yet | 2026-11-15 |

## Q2 base case (d1, base community)

Gurobi settings: 6 threads, relative gap 1e-4, 600 s (D20). DP and DP^BB stop on the gap, so they repeat exactly.
Hard IR stops on the time limit without a solution; that outcome is the result. The fee step stops on the gap (it starts from DP^BB's optimal solution).

| Quantity | Value | Source | Report | Verified |
|---|---|---|---|---|
| DP cost vs C | 372.16 DKK = C (gap 6e-14 DKK); posted prices = C's internal prices in every hour | E-Q2-DP, E-Q2-VAL | not yet | 2026-11-15 |
| DP manager budget / IR vs R | 163.77 DKK (= C's rent) / 3 of 16 (= C) | E-Q2-DP | not yet | 2026-11-15 |
| DP total IR shortfall vs R | 149.92 DKK over 13 members | E-Q2-DP | not yet | 2026-11-15 |
| DP indifferent member-hours | 220. Marginal load class by congested hour: L4 in h11, L3 in h9–10 and h12–13, L2 in h14, L1 in h8; every load in h0–7 and h23 | E-Q2-DP (`member_hourly["indifferent"]`) | not yet | 2026-11-15 |
| DP^BB indifferent member-hours | 264 (DP: 220) | E-Q2-BB, E-Q2-VAL | not yet | 2026-11-15 |
| DP model size / solve | 8512 variables, 6912 constraints, 2960 complementarity pairs / 0.1 s (start from C) | E-Q2-DP | not yet | 2026-11-15 |
| DP^BB cost vs C | 372.18 DKK, +0.022 DKK (gap 5.9e-5, so the optimum is within [372.16, 372.18]); budget 0.00, also against the bill rebuilt from the net demand (176.20 DKK; +5.5e-08); no hour imports and exports at once, no penalty. Solve 78 s with the exact bill (≈ 270 s before D21); 8536 variables, 6937 constraints, 2960 KKT pairs + 48 meter SOS1 | E-Q2-BB, E-Q2-VAL | not yet | 2026-11-15 |
| DP^BB IR vs R; blocking members | 10 of 16; C1, C2, C3, C4, C3_B, C4_B short by 84.54 DKK in total (13.54, 16.16, 21.15, 23.15, 4.28, 6.28). The split between members is not unique (another run at the same welfare gave 84.93); the run with the exact bill gave the same 84.54 split | E-Q2-BB | not yet | 2026-11-15 |
| DP^BB prices vs C's prices | The rent is returned in the export hours: price 12.50 DKK/kWh (= upper bound) in h19, where the community exports and every member sits at a bound | E-Q2-BB (hourly) | not yet | 2026-11-15 |
| Manager earnings per hour, C vs DP^BB | C keeps 163.77 DKK (= cap x cap value in every hour). DP^BB earns 164.04 DKK in h0–16 and h23 (as C, except +0.14 DKK in each of h15 and h16; corrected from 164.07), then pays out −121.20 DKK in h19, −40.09 DKK in h20 and −2.75 DKK in h17, h18 and h22: 0.00 over the day | E-Q2-BB, E-Q1-C (`hourly.csv`: `manager_earnings`) | not yet | 2026-11-15 |
| DP^BB,IR (hard) | No solution found within 600 s (neither shown feasible nor infeasible) | E-Q2-IR | not yet | 2026-11-15 |
| DP^BB,IR (hard, one uniform price) | No solution within 600 s in `question2_compare` too (started from DP^BB); feasibility unresolved, not proven infeasible | E-Q2-IR, E-Q2-CMP | not yet | 2026-11-15 |
| DP^BB,IR-fee: cost and IR | 372.18 DKK (= DP^BB; the fees change no schedule); 16 of 16 members not worse off than R after the fees (14 of 16 vs I); budget 0.00 | E-Q2-CMP, E-Q2-FEE | not yet | 2026-11-15 |
| DP^BB,IR-fee: the fees | 84.54 DKK moved. Rebates: C1 13.54, C2 16.16, C3 21.15, C4 23.15, C3_B 4.28, C4_B 6.28. Payments: C1_PVB 20.60, C2_PVB 18.40, C3_PVB 14.57, C4_PVB 13.04, C1_PV 7.50, C2_PV 5.47, C1_B 2.65, C3_PV 1.65, C2_B 0.55, C4_PV 0.12 | E-Q2-CMP (`Q2/compare/d1/members.csv`) | not yet | 2026-11-15 |
| Three-step decomposition (value recovered = share of C's 26.08 DKK saving over R) | DP 100.00 % (cost +0.00 vs C); DP^BB 99.92 % (+0.02, the cost of budget balance); DP^BB,IR no solution in 600 s; DP^BB,IR-fee 99.92 % (+0.00 for IR with fees). Members not worse off than R: C 3, DP 3, DP^BB 10, fee step 16. Energy above the cap 0.00 kWh and peak 9.39 kW in every step | E-Q2-CMP (`Q2/compare/d1/summary.csv`) | not yet | 2026-11-15 |

## Figures

| Figure | Command | File | Report |
|---|---|---|---|
| R, I, C: import at the DSO meter vs the cap | `python main.py --question question1_{base,individual,community} --visuals` | `results/Q1/{R,I,C}/d1/imports_vs_cap.png` | not yet |
| C: internal price and value of the cap | `python main.py --question question1_community --visuals` | `results/Q1/C/d1/prices.png` | not yet |
| Member costs under R, I and C | `python main.py --question question1_compare --visuals` | `results/Q1/compare/d1/member_costs.png` | not yet |
| DP variants: import vs cap; posted price and manager earnings per hour, with C in grey | `python main.py --question question2_dp[_bb[_ir[_fee]]] --visuals` | `results/Q2/<variant>/d1/{imports_vs_cap,prices}.png` | not yet |
| Member benefit against R under C and the pricing steps, with totals | `python main.py --question question2_compare --visuals` | `results/Q2/compare/d1/member_benefits.png` | not yet |
| Pricing steps along the cap: total cost and members not worse off than R | `python main.py --question question2_sweep_cap --visuals` | `results/Q2/sweeps/d1/cap.png` | not yet |
| Sweep β (cost) and f (cost, energy above the cap, peak) | `python main.py --question question1_sweep_{discount,cap} --visuals` | `results/Q1/sweeps/d1/{discount,cap}.png` | not yet |

The slope × asset benefit matrix, the hourly congestion rent and the penalty sweep are report tables, not figures.

## Hypotheses and outcomes

Each hypothesis was written in PLAN.md before its experiment ran (the assignment requires this); it moves here,
with the outcome, once the experiment has run. Hypotheses of experiments that have not run yet stay in PLAN.md.

| Hypothesis (recorded before the run) | Outcome |
|---|---|
| **H-β** (2026-11-04): R is flat without a contract. I and C costs fall roughly linearly with β. C beats R above a break-even β in (0, 0.75); I beats R only near β = 1, or never. DSO metrics barely change with β | Confirmed for the break-evens and the DSO metrics (the shape of the cost curves is not registered): C = R at β* ≈ 0.48; I never beats R on the grid (458.05 DKK at β = 1 vs 398.24); peak and exceedance of C and I are the same at every β (E-Q1-SWB) |
| **H-cap** (2026-11-04, f from 0.8 to 5): tighter caps raise I and C costs. C keeps import at the cap until its flexibility is used up, then pays penalties. I exceeds earlier, because individual caps cannot be pooled. As the cap loosens, C tends to its no-cap solution; R's exceedance grows as the cap tightens | Confirmed: C meets the cap from f between 0.88 and 0.90 and exceeds below; I meets it only from f between 2.25 and 2.5; C's cap stops binding at f = 6.0, where its cost equals the no-cap cost of 302.91 DKK (E-Q1-SWF) |
| **H-α** (2026-11-04, α from 0.25 to 20): below the largest hourly cap rent, C pays penalties instead of shifting; above that threshold, a higher α changes nothing | Consistent: C meets the cap from α between 4.3 and 4.5, just above C's largest cap value plus the import tariff (4.185 + 0.125 = 4.31 DKK/kWh) (E-Q1-SWA) |
| **H-DP** (2026-11-15): DP reproduces C's welfare exactly; C's prices support its schedule under optimistic member responses; without BB the manager's budget is about C's congestion rent | Confirmed: DP = C to 1.7e-13 DKK, posted prices = C's internal prices in every hour, budget 163.77 DKK = C's rent (E-Q2-DP, E-Q2-VAL) |
| **H-BB** (2026-11-15): BB is feasible with a small positive welfare cost; lower prices return the rent, limited by the PV owners | Cost confirmed: +0.022 DKK against C. Mechanism different: the rent is returned through *high* prices in the export hours (12.50 DKK/kWh in h19), which pay the exporting members (E-Q2-BB) |
| **H-IR** (2026-11-15): uniform-price IR may be hard, because the community's gain over R is small; the blockers are stiff members without assets | No solution within 600 s (unresolved, not proven infeasible). Under DP^BB the blockers are C1–C4 (no assets) and C3_B, C4_B (batteries, stiff slopes) (E-Q2-IR, E-Q2-BB). To re-verify with the exact bill (overnight runs) |
| **H-fee**, base case (2026-11-15): fixed fees make everybody IR at no welfare cost beyond BB, moving about 84.5 DKK from gaining asset owners to worse-off members | Confirmed: 16 of 16 members not worse off than R, cost = DP^BB's, 84.54 DKK of rebates paid mostly by the PV and PV + battery owners (E-Q2-CMP). To re-verify with the exact bill (overnight runs). The cap part of H-fee is still open (PLAN.md) |
| **H-exact**, base case (2026-11-15): with the exact bill (D21), DP^BB's cost stays within 0.02 DKK of 372.18 and its budget against the rebuilt bill is zero | Confirmed: 372.18 DKK, budget +5.5e-08 DKK against the rebuilt bill, same members short by the same 84.54 DKK; solve 78 s (E-Q2-BB, E-Q2-VAL). The tight-cap part is open (H-cap-BB in PLAN.md) |

## Q3 scenario sets

| Set | N | Seed | Hyper-parameters | File |
|---|---|---|---|---|
| _none yet_ | | | | |
