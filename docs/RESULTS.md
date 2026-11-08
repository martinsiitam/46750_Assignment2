# RESULTS — registry of every number and figure in the report

Each row links a reported value to the command that produces it. When a re-run changes a value,
update the row and set *Report* to `STALE` until the human has updated Overleaf.
*Verified* = the date and commit at which the command was last run and the value matched.

## Commands

| ID | Command | Produces |
|---|---|---|
| E-Q1-R | `python main.py --question question1_base` | R: member table + community summary |
| E-Q1-I | `python main.py --question question1_individual` | I: member table + community summary |
| E-Q1-C | `python main.py --question question1_community` | C: member table, settlement, manager budget |
| E-Q1-CMP | `python main.py --question question1_compare [--visuals]` | R vs I vs C: Table 5 with differences, settlement, IR, by type, rent |
| E-Q1-SWB | `python main.py --question question1_sweep_discount [--visuals]` | β sweep (0–1), R/I/C |
| E-Q1-SWF | `python main.py --question question1_sweep_cap [--visuals]` | cap factor f sweep (0.8–7), R/I/C |
| E-Q1-SWA | `python main.py --question question1_sweep_penalty [--visuals]` | penalty α sweep (0.25–20), R/I/C |
| E-Q1-VAL | `python main.py --question validate_q1 [--day dX]` | Validation V1–V11 incl. V10 tie-break checks and V11 mix guard (all PASS on d1–d7, 2026-11-04) |

Model runs save CSVs to `results/<community>/<day>/q1_<model>_{members,hourly,member_hourly,summary}.csv`.

R's energy above the cap is not unique across its optimal schedules (66.30–66.70+ kWh on d1). R uses the
least-exceedance schedule (DECISIONS D13), so the reported value is 66.30 kWh; the report snapshot's 66.70 is stale.

## Q1 base case (d1, base community)

| Quantity | Value | Source | Report | Verified |
|---|---|---|---|---|
| R total economic cost | 398.24 DKK | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-04 (refactored CommunityDispatch; V1 PASS) |
| R daily gross imports | 173.39 kWh | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-04 |
| R peak import | 27.60 kW | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-04 |
| R hours above cap / energy above cap | 9 h / **66.30 kWh** (D13 tie-break; was 66.70) | E-Q1-R | §1.1.3, Tab. 5: **STALE** (report shows 66.70) | 2026-11-04 |
| R cost C4 / C4_PVB / C1_B | 27.10 / 22.85 / 25.53 DKK | E-Q1-R, E-Q1-CMP (members) | §1.1.3, §1.2.3 | 2026-11-04 (V9) |
| Daily consumption of every member | 16.17 kWh | E-Q1-CMP (scalars) | §1.1.3 | 2026-11-04 |
| I total cost | 480.13 DKK | E-Q1-I | §1.2.3, Tab. 5 | 2026-11-04 |
| I daily imports / peak / above cap | 167.54 kWh / 11.08 kW / 4.29 kWh (3 h) | E-Q1-I | §1.2.3, Tab. 5 | 2026-11-04 |
| I cost C1_B / C4 (C4 discomfort) | 21.68 / 50.35 (21.26) DKK | E-Q1-I | §1.2.3 | 2026-11-04 |
| C total economic cost | 372.16 DKK | E-Q1-C | §1.3.3, Tab. 5 | 2026-11-04 |
| C local cost / grid bill | 193.16 / 179.00 DKK | E-Q1-C | §1.3.3 | 2026-11-04 |
| C net member payments / manager surplus | 342.77 / 163.77 DKK | E-Q1-C | §1.3.3 | 2026-11-04 |
| C imports / peak / above cap | 180.08 kWh / 9.39 kW / 0.00 kWh | E-Q1-C | §1.3.3, Tab. 5 | 2026-11-04 |
| C hours the shared cap binds (`hours_shared_cap_binding`) | 18 of 24 h (matches the assignment text) | E-Q1-C | not yet | 2026-11-04 |
| I individual caps binding (member-hours / hours with ≥1 member at its cap) | 276 of 384 / 21 of 24 h | E-Q1-I | not yet | 2026-11-04 |
| I hours with aggregate import at/above the community cap (comparison only) | 11 h | E-Q1-I | not yet | 2026-11-04 |
| C saving vs R / vs I | 26.08 DKK (6.55 %) / 107.97 DKK | E-Q1-CMP (scalars) | §1.4 | 2026-11-04 |
| Combined settled cost of the members under C | 535.93 DKK | E-Q1-CMP (scalars) | §1.3.3 | 2026-11-04 (V9) |
| Manager budget = congestion rent Σ cap·μ | 163.77 = 163.77 DKK | E-Q1-CMP (scalars, rent) | not yet | 2026-11-04 (V10) |
| IR vs R / vs I / both | 3 / 8 / 3 members (both: C1_PV, C1_PVB, C2_PVB) | E-Q1-CMP (members) | §1.3.3 | 2026-11-04 (V9) |
| Benefit by asset class vs R / vs I (marginal averages; hide the interaction) (none, battery, PV, PV+bat) | −18.52/−6.47, −14.38/−12.45, −2.86/1.97, 1.34/3.00 DKK | E-Q1-CMP (by_type) | not yet | 2026-11-04 |
| Benefit vs R by slope (rows 0.25→2) × asset (none, PV, battery, PV+bat) | 0.25: −13.56, +2.13, −9.33, +6.49; 0.5: −16.18, −0.52, −12.06, +3.62; 1: −21.16, −5.52, −17.06, −1.38; 2: −23.16, −7.52, −19.06, −3.38 DKK | E-Q1-CMP (matrix) | not yet | 2026-11-04 |
| Benefit vs I by slope × asset (same layout) | 0.25: −8.55, +2.92, −13.18, +6.25; 0.5: −8.87, +1.39, −13.76, +3.97; 1: −8.55, −0.42, −14.59, +0.43; 2: +0.08, +3.97, −8.25, +1.36 DKK | E-Q1-CMP (matrix) | not yet | 2026-11-04 |
| Benefit decomposition per member (discomfort, PV, grid/payment vs R and vs I) | components sum to the benefit (asserted) | E-Q1-CMP (members, matrix) | not yet | 2026-11-04 |
| Premium over day-ahead paid under C (none, battery, PV, PV+bat) | 97.10, 81.43, 13.11, −3.16 DKK | E-Q1-CMP (by_type) | not yet | 2026-11-04 |
| Rent in hour 11 / hours with rent | 39.30 DKK / 18 h | E-Q1-CMP (rent) | not yet | 2026-11-04 |
| R hours above the cap / R max exceedance | hours 4 and 8–15 / 18.21 kW | E-Q1-R (hourly, summary) | report rewrite 2026-11-08 | 2026-11-08 |
| C internal price range / max cap dual | λ from 1.41 to 5.41 DKK/kWh / max μ = 4.185 DKK/kW (hour 11) | E-Q1-C (hourly) | report rewrite 2026-11-08 | 2026-11-08 |
| Individual caps κ_n·P̄ (PV owners / others) | ≈ 0.18–0.19 kW / ≈ 0.98–1.00 kW | contract file (individual caps, d1) | report rewrite 2026-11-08 | 2026-11-08 |
| Discomfort by slope class (0.25, 0.5, 1, 2), DKK — R / I / C | 3.62, 0.06, 0, 0 / 7.98, 14.20, 28.28, 56.57 / 14.02, 22.21, 10.32, 0.84 (selected schedules; per-member split need not be unique, totals are) | E-Q1-R/I/C (members) | report rewrite 2026-11-08 | 2026-11-08 |
| DSO tariff + penalty revenue R / I / C (base) | 93.88 / 64.73 / 24.70 DKK | E-Q1-SW* (base row) | report rewrite 2026-11-08 | 2026-11-08 |
| Model size R / I / C (variables / constraints), solve time | 2528/2553, 3272/3297, 1832/2217; each < 0.1 s | E-Q1-SWF (base row) | report rewrite 2026-11-08 (appendix) | 2026-11-08 |

## Q1 sensitivity study (base, d1; thresholds bisected on fresh solves to a 0.001 bracket)

Revised 2026-11-04 after review R-Q1-017–022: I and C use the least-gross-exchange flow selection (D14), the cap grid
runs to f = 7, and every threshold is bisected (`q1_sweep_*_breakeven.csv`: value, lower, upper, holds_at,
fails_at, method). **Thresholds are approximate** (≈ bracket midpoint): the condition is verified at `holds_at` and
violated at `fails_at`, assuming monotonicity inside the bracket. Never quote a rounded value as an exact boundary
(R-Q1-021).

| Quantity | Value | Source | Report | Verified |
|---|---|---|---|---|
| C = R break-even in β / I vs R in β | β* ≈ 0.484: C beats R at 0.484375, not at 0.483594 (at β = 0.48 C still costs 0.37 DKK more) / I never pays on the tested range (458.05 at β = 1) | E-Q1-SWB (breakeven) | not yet | 2026-11-04 |
| Shape of cost in β | concave piecewise linear; C's slope −87.5 → −100.2 DKK per unit β; +2.02 DKK above the chord at β = 0.5 | E-Q1-SWB (table) | not yet | 2026-11-04 |
| C imports / exports, β = 0 → 1 | 165.42 → 184.17 kWh / 12.00 → 23.28 kWh (no simultaneous exchange) | E-Q1-SWB (table) | not yet | 2026-11-04 |
| Peak and exceedance in β (C / I) | 9.39 kW, 0 kWh / 11.08 kW, 4.29 kWh at every β | E-Q1-SWB (table) | not yet | 2026-11-04 |
| C = R / I = R break-even in f | ≈ 1.139 (holds 1.139375, fails 1.13875) / ≈ 1.847 (holds 1.847656, fails 1.846875) | E-Q1-SWF (breakeven) | not yet | 2026-11-04 |
| C cap physically meetable / economically met: transitions | ≈ 0.875 (meetable at 0.875625; at 0.875 min possible excess 0.0012 kWh) / ≈ 0.880 (met at 0.880625; **f = 0.88 still exceeds, 0.051 kWh**) | E-Q1-SWF (breakeven) | not yet | 2026-11-04 |
| C exceedance at f = 0.88 / 0.86 (of which unavoidable) | 0.05 (0) / 3.52 (2.37) kWh | E-Q1-SWF (table: min_possible_excess) | not yet | 2026-11-04 |
| I meets the cap: transition / I base exceedance unavoidable | ≈ 2.477 (holds 2.477539, fails 2.476562) / 4.29 of 4.29 kWh | E-Q1-SWF (breakeven, table) | not yet | 2026-11-04 |
| C cap economically slack: transition | ≈ 5.854 (zero rent at 5.854492, positive at 5.853516); zero-rent points cost = no-cap 302.91 DKK (checked) | E-Q1-SWF (breakeven) | not yet | 2026-11-04 |
| C peak above R's peak | from f = 4 (28.9 kW; 36.1 kW at f = 5) | E-Q1-SWF (table) | not yet | 2026-11-04 |
| Members IR vs R under C along f; budget when C exceeds | 3 (f = 1.3) → 16 (f ≥ 2.5); 964 DKK at f = 0.88, 1135 at f = 0.8 | E-Q1-SWF (table) | not yet | 2026-11-04 |
| C meets the cap / I = R break-even in α | ≈ 4.310 (holds 4.310156, fails 4.309375; ≈ 0.125 + 4.18) / ≈ 1.496 (I pays at 1.495117, not at 1.496094) | E-Q1-SWA (breakeven) | not yet | 2026-11-04 |
| DSO: revenue forgone per kWh removed (C / I), base | 1.04 / 0.47 DKK/kWh (69.17 / 29.15 DKK) | E-Q1-SW* (table, base row) | not yet | 2026-11-04 |

## Figures

| Figure | Command | File | Report |
|---|---|---|---|
| R: import vs cap | `python main.py --question question1_base --visuals` | `results/base/d1/figures/q1_R_imports_vs_cap.pdf` | not yet |
| R: prices & cap dual | `python main.py --question question1_base --visuals` | `results/base/d1/figures/q1_R_prices.pdf` | not yet |
| R: cost per member vs R | `python main.py --question question1_base --visuals` | `results/base/d1/figures/q1_R_costs.pdf` | not yet |
| R: load-shift heatmap | `python main.py --question question1_base --visuals` | `results/base/d1/figures/q1_R_load_shift.pdf` | not yet |
| I: import vs cap | `python main.py --question question1_individual --visuals` | `results/base/d1/figures/q1_I_imports_vs_cap.pdf` | not yet |
| I: prices & cap dual | `python main.py --question question1_individual --visuals` | `results/base/d1/figures/q1_I_prices.pdf` | not yet |
| I: cost per member vs R | `python main.py --question question1_individual --visuals` | `results/base/d1/figures/q1_I_costs.pdf` | not yet |
| I: load-shift heatmap | `python main.py --question question1_individual --visuals` | `results/base/d1/figures/q1_I_load_shift.pdf` | not yet |
| C: import vs cap | `python main.py --question question1_community --visuals` | `results/base/d1/figures/q1_C_imports_vs_cap.pdf` | not yet |
| C: prices & cap dual | `python main.py --question question1_community --visuals` | `results/base/d1/figures/q1_C_prices.pdf` | not yet |
| C: cost per member vs R | `python main.py --question question1_community --visuals` | `results/base/d1/figures/q1_C_costs.pdf` | not yet |
| C: load-shift heatmap | `python main.py --question question1_community --visuals` | `results/base/d1/figures/q1_C_load_shift.pdf` | not yet |

| C: benefit per member vs R and vs I | `python main.py --question question1_compare --visuals` | `results/base/d1/compare/figures/q1_compare_benefits.pdf` | not yet |
| C: benefit by slope × asset class vs R and vs I (heatmaps) | `python main.py --question question1_compare --visuals` | `results/base/d1/compare/figures/q1_compare_benefit_matrix.pdf` | not yet |
| Sweep β (cost, above cap, peak; R/I/C) | `python main.py --question question1_sweep_discount --visuals` | `results/base/d1/sweeps/figures/q1_sweep_discount.pdf` | not yet |
| Sweep f | `python main.py --question question1_sweep_cap --visuals` | `results/base/d1/sweeps/figures/q1_sweep_cap.pdf` | not yet |
| Sweep α (check) | `python main.py --question question1_sweep_penalty --visuals` | `results/base/d1/sweeps/figures/q1_sweep_penalty.pdf` | not yet |

## Q3 scenario sets

| Set | N | Seed | Hyper-parameters | File |
|---|---|---|---|---|
| _none yet_ | | | | |
