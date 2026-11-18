# RESULTS — registry of every number and figure in the report

Each row links a reported value to the command that produces it. When a re-run changes a value,
update the row and set *Report* to `STALE` until the human has updated Overleaf.
*Verified* = the date at which the command was last run and the value matched.

**2026-11-15: `results/` was cleared and reorganised** as `results/<question>/<model>/<day>/` (e.g. `results/Q1/C/d1/`).
Only the user generates results (AGENTS.md rule 16). The values below come from runs before the clearing; a row
counts as re-verified once the user's new run reproduces it. Figures now name the models in plain words.
**Re-verified by the user's runs after the reorganisation and the exact-bill change (2026-11-15 23:07):** `question1_community` (C: 372.16 DKK, grid bill 179.00, payments 342.77, budget 163.77, 1832/2216) and `question2_dp` (DP = C to 1.7e-13 DKK, prices = C's, 3 of 16 IR, shortfall 149.92, 220 indifferent member-hours, 8512/6912, 2960 pairs). New metric for DP: the bill rebuilt from the net demand is 179.00 DKK, equal to the model's bill, and the budget against it is 163.77 DKK (C's rent); no hour imports and exports at once. `validate_q1` and `validate_q2` pass (incl. the new `Q2-BB-real-bill`: +5.5e-08 DKK). `question2_dp_bb` with the exact bill (D21) reproduces the old DP^BB numbers exactly (H-exact confirmed on the base case); its rows below are re-verified.
**Re-verified by `question2_compare` (finished 2026-11-16 00:00):** every DP^BB, DP^BB,IR and DP^BB,IR-fee row of the base case reproduces with the exact bill (372.18 DKK; 16 of 16 not worse off after the fees; 84.54 DKK moved), and every budget is zero against the bill rebuilt from the net demand.
**Re-verified by the user's runs of 2026-11-16 (09:57–10:21), after the fixes of R-Q1-047 and R-Q2-046:** every Q1 command (every Q1 row below matches, except R's discomfort split by class, which is not unique: R-Q1-051), `question2_dp` and `question2_dp_bb` (same numbers; `member_hourly.csv` holds the 220 and 264 indifferent member-hours), and `question2_sweep_cap` (see § Q2 sensitivity to the cap).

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
| E-Q2-BB | `python main.py --question question2_dp_bb` | DP^BB: the same + zero budget (≈ 1.2 min) |
| E-Q2-IR | `python main.py --question question2_dp_bb_ir` | DP^BB,IR (hard IR vs R): a solution, or "no solution" (600 s) |
| E-Q2-IRS | `python main.py --question question2_dp_bb_ir_soft` | **STALE / removed:** superseded by E-Q2-FEE |
| E-Q2-FEE | `python main.py --question question2_dp_bb_ir_fee` | DP^BB,IR-fee: the fixed daily fee of every member and IR after the fees |
| E-Q2-CMP | `python main.py --question question2_compare [--visuals]` | The pricing steps against R, I and C: `Q2/compare/<day>/summary.csv`, `members.csv`, `member_benefits.png` (≈ 15 min). Members not worse off and their shortfall are counted after the fees for the fee step |
| E-Q2-SWF | `python main.py --question question2_sweep_cap [--visuals]` | The pricing steps along the cap factor f: `Q2/sweeps/<day>/cap.csv`, `cap.png` (≈ 25 min) |
| E-Q2-VAL | `python main.py --question validate_q2` | DP = C, C's prices reproduce C, KKT residuals of DP and DP^BB, DP^BB's budget against the bill rebuilt from the net demand (≈ 6 min) |

Model runs save `summary.csv`, `members.csv`, `hourly.csv` and `member_hourly.csv` to `results/<question>/<model>/<day>/` (for Q2, `member_hourly.csv` marks the indifferent member-hours; runs before 2026-11-16 wrote `indifferent_hours.csv` instead).

Several schedules are optimal in R, I and C; costs are unique, flows are not. The reported schedule is the one
Gurobi returns (DECISIONS D13). Since 2026-11-15 no tie-break solve selects among them.

## Q1 base case (d1, base community)

The results section of [Question1.md](Question1.md#8-results) collects the base comparison, settlement by member
type and contract sensitivities from these registered runs. Its tables were checked against the saved Q1 CSV
files on 2026-11-16; this documentation check does not represent a new model or validation run. Existing report
statuses below are unchanged.

| Quantity | Value | Source | Report | Verified |
|---|---|---|---|---|
| R total economic cost | 398.24 DKK | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-16 |
| R local cost / grid bill | 152.66 / 245.58 DKK | E-Q1-R, E-Q1-CMP (`summary.csv`) | not yet | 2026-11-16 |
| R daily gross imports | 173.39 kWh | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-16 |
| R peak import | 27.60 kW | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-16 |
| R hours above cap / energy above cap | 9 h (hours 4 and 8–15) / 66.70 kWh, max 18.21 kW. Not unique: R's optimal schedules range from about 66.3 to 66.7 kWh (the 66.3 came from the second solve removed on 2026-11-15; no current command reproduces it, so the range does not go in the report) | E-Q1-R | §1.1.3, Tab. 5 (matches the report again) | 2026-11-16 |
| R cost C4 / C4_PVB / C1_B | 27.10 / 22.85 / 25.53 DKK | E-Q1-R, E-Q1-CMP (members) | §1.1.3, §1.2.3 | 2026-11-16 |
| Daily consumption of every member | 16.17 kWh | E-Q1-CMP (scalars) | §1.1.3 | 2026-11-16 |
| I total cost | 480.13 DKK | E-Q1-I | §1.2.3, Tab. 5 | 2026-11-16 |
| I local cost / grid bill | 258.97 / 221.16 DKK | E-Q1-I, E-Q1-CMP (`summary.csv`) | not yet | 2026-11-16 |
| I daily imports / peak / above cap | 167.54 kWh / 11.08 kW / 4.29 kWh (3 h) | E-Q1-I | §1.2.3, Tab. 5 | 2026-11-16 |
| I cost C1_B / C4 (C4 discomfort) | 21.68 / 50.35 (21.26) DKK | E-Q1-I | §1.2.3 | 2026-11-16 |
| C total economic cost | 372.16 DKK | E-Q1-C | §1.3.3, Tab. 5 | 2026-11-16 |
| C local cost / grid bill | 193.16 / 179.00 DKK | E-Q1-C | §1.3.3 | 2026-11-16 |
| C net member payments / manager surplus | 342.77 / 163.77 DKK | E-Q1-C | §1.3.3 | 2026-11-16 |
| C imports / peak / above cap | 180.08 kWh / 9.39 kW / 0.00 kWh | E-Q1-C | §1.3.3, Tab. 5 | 2026-11-16 |
| C hours the shared cap binds | 18 of 24 h | E-Q1-C, E-Q1-CMP (scalars) | not yet | 2026-11-16 |
| I individual caps binding (member-hours / hours with ≥1 member at its cap) | 276 of 384 / 21 of 24 h | E-Q1-I | not yet | 2026-11-16 |
| I hours with aggregate import at/above the community cap (comparison only) | 11 h | E-Q1-I | not yet | 2026-11-16 |
| C saving vs R / vs I | 26.08 DKK (6.55 %) / 107.97 DKK | E-Q1-CMP (scalars) | §1.4 | 2026-11-16 |
| Combined settled cost of the members under C | 535.93 DKK | E-Q1-CMP (scalars) | §1.3.3 | 2026-11-16 |
| Manager budget = congestion rent Σ cap·μ | 163.77 = 163.77 DKK | E-Q1-CMP (scalars, rent) | not yet | 2026-11-16 |
| IR vs R / vs I / both | 3 / 8 / 3 members (both: C1_PV, C1_PVB, C2_PVB) | E-Q1-CMP (members) | §1.3.3 | 2026-11-16 |
| Members who do better in I than in R | C1_B (21.68 vs 25.53 DKK), C2_B (24.10 vs 25.80), C1_PVB (22.47 vs 22.71); the other 13 do better in R, and so does the community (R 398.24 vs I 480.13), which makes R the community's outside option (D18) | E-Q1-CMP (members) | not yet | 2026-11-16 |
| Benefit vs R by slope (rows 0.25→2) × asset (none, PV, battery, PV+bat) | 0.25: −13.56, +2.13, −9.33, +6.49; 0.5: −16.18, −0.52, −12.06, +3.62; 1: −21.16, −5.52, −17.06, −1.38; 2: −23.16, −7.52, −19.06, −3.38 DKK | E-Q1-CMP (matrix) | not yet | 2026-11-16 |
| Benefit vs I by slope × asset (same layout) | 0.25: −8.55, +2.92, −13.18, +6.25; 0.5: −8.87, +1.39, −13.76, +3.97; 1: −8.55, −0.42, −14.59, +0.43; 2: +0.08, +3.97, −8.25, +1.36 DKK | E-Q1-CMP (matrix) | not yet | 2026-11-16 |
| Rent in hour 11 / hours with rent | 39.30 DKK / 18 h | E-Q1-CMP (rent) | not yet | 2026-11-16 |
| C internal price range / max cap dual | λ from 1.41 to 5.41 DKK/kWh / max μ = 4.185 DKK/kW (hour 11) | E-Q1-C (hourly) | report rewrite 2026-11-08 | 2026-11-16 |
| Individual caps κ_n·P̄ (PV owners / others) | ≈ 0.18–0.19 kW / ≈ 0.98–1.00 kW | contract file (individual caps, d1) | report rewrite 2026-11-08 | 2026-11-16 |
| Discomfort by slope class (0.25, 0.5, 1, 2), DKK — R / I / C | 3.42, 0.06, 0, 0 / 7.98, 14.20, 28.28, 56.57 / 14.02, 22.21, 10.32, 0.84 (one optimal schedule each; only the totals are unique. R's L1 value was 3.62 in an earlier run, R-Q1-051) | E-Q1-R/I/C (members) | **STALE** (report rewrite 2026-11-08 used R's 3.62) | 2026-11-16 |
| Load deviation by slope class (0.25, 0.5, 1, 2), kWh — R / I / C | 13.68, 0.12, 0, 0 / 31.90, 28.40, 28.28, 28.28 / 56.10, 44.42, 10.32, 0.42. Under I every class shifts about as much as the others (each member must meet its own cap); under C the flexible classes shift for the stiff ones (one optimal schedule each) | E-Q1-R/I/C (`summary.csv`: `load_deviation_kWh_slope_*`) | not yet | 2026-11-16 |
| Hours in which each class shifts under C | L1 moves 1 kWh per member out of h8–14 into h0–6; L2 out of h9–14 into h0–5 and h23; L3 out of h10–11 into h0–1; L4 only 0.2 kWh in total, out of h11 (the dearest hour, internal price 5.41 DKK/kWh) into h5. One optimal schedule (D10) | E-Q1-C (`member_hourly.csv`: load − reference) | not yet | 2026-11-16 |
| DSO tariff + penalty revenue R / I / C (base) | 93.88 / 64.73 / 24.70 DKK | E-Q1-SW* (base row) | report rewrite 2026-11-08 | 2026-11-16 |
| Model size R / I / C (variables / constraints), solve time | 2504/2528, 3272/3296, 1832/2216; each < 0.1 s | E-Q1-SWF (base row) | appendix: **STALE** (was 2528/2553, 3272/3297, 1832/2217) | 2026-11-16 |
| Total load deviation and discomfort cost, I / C | 116.88 kWh, 107.03 DKK / 111.26 kWh, 47.39 DKK (sums of the class rows above; returned schedules). C takes 90 % of its deviation from the classes 0.25 and 0.5 | E-Q1-I, E-Q1-C (members) | proposed 2026-11-17 (§1.4) | 2026-11-16 |
| C's internal price steps | 1.41 DKK/kWh in h0–7 and h23 (= the PV cost); 1.91 in h8, 2.41 in h14, 3.41 in h9–10 and h12–13, 5.41 in h11: 1.41 + 2·c_L for c_L = 0.25, 0.5, 1, 2. Discounted import price in h11: 1.225 | E-Q1-C (`hourly.csv`: `internal_price`, `price`) | proposed 2026-11-17 (§1.3.3) | 2026-11-16 |
| Rent in hours 9–14 | 126.86 DKK, 77 % of 163.77 | E-Q1-C (`hourly.csv`: `cap` × `cap_dual`) | proposed 2026-11-17 (§1.3.3) | 2026-11-16 |
| Sum of the members' benefits against R under C | −137.69 DKK = 26.08 (community saving) − 163.77 (rent) | E-Q1-CMP (`summary.csv`) | proposed 2026-11-17 (§1.3.3) | 2026-11-16 |
| Average price paid by a member without assets, R → C | C1: 1.58 → 2.27 DKK/kWh; C4: 1.68 → 3.11 (grid cost or payment over 16.17 kWh) | E-Q1-R, E-Q1-C (members) | proposed 2026-11-17 (§1.3.3) | 2026-11-16 |
| Value of an asset to its owner (cost without − cost with, same slope), R / I / C | PV: 2.95–2.99 / 7.16–14.74 / 18.63 DKK. Battery: 1.17–1.30 / 10.03–13.73 / 5.40 DKK | E-Q1-CMP (members) | proposed 2026-11-17 (§1.3.3) | 2026-11-16 |
| I: import above the own cap that cannot be avoided | A member without assets has a cap of 0.98 kW and a lowest allowed load of 1.10, 1.40 and 1.34 kWh/h in h11–13: 0.91 kWh. Over all members 4.29 kWh, unchanged from α = 6 to 20 | E-Q1-I (`member_hourly.csv`), E-Q1-SWA | proposed 2026-11-17 (§1.5) | 2026-11-16 |

## Q1 sensitivity study (base, d1)

Break-evens are read from the grid (D11): `value` is the linear interpolation of value_vs_R = 0 between the two grid
points `lower` and `upper`; "meets the cap" is given as the bracket of grid points. Write them with ≈. The report's
§1.5 is not written yet, so no report number is stale.

| Quantity | Value | Source | Report | Verified |
|---|---|---|---|---|
| C = R break-even in β / I vs R in β | β* ≈ 0.48 (between 0.45 and 0.50) / I never pays on the grid (458.05 DKK at β = 1, vs R 398.24) | E-Q1-SWB (breakeven, table) | not yet | 2026-11-16 |
| C imports / exports, β = 0 → 0.95 | 165.42 kWh / 12.00 kWh at β = 0. At β = 1 the tariffs are zero, so simultaneous import and export is free and C's gross flows are not unique (225.36 / 64.47 kWh; costs unaffected) | E-Q1-SWB (table) | not yet | 2026-11-16 |
| Peak and exceedance in β (C / I) | 9.39 kW, 0 kWh / 11.08 kW, 4.29 kWh at every β | E-Q1-SWB (table) | not yet | 2026-11-16 |
| C = R / I = R break-even in f | ≈ 1.14 (between 1.12 and 1.14) / ≈ 1.85 (between 1.80 and 1.85) | E-Q1-SWF (breakeven) | not yet | 2026-11-16 |
| C meets the cap / I meets the cap | from f between 0.88 and 0.90 (at f = 0.88 C still exceeds by 0.05 kWh) / from f between 2.25 and 2.5 | E-Q1-SWF (breakeven, table) | not yet | 2026-11-16 |
| C exceedance at f = 0.86 / 0.80 | 3.52 / 13.92 kWh | E-Q1-SWF (table) | not yet | 2026-11-16 |
| C cap no longer binds (zero rent) | from f = 6.0 on the grid; cost there = no-cap cost 302.91 DKK | E-Q1-SWF (table) | not yet | 2026-11-16 |
| C peak above R's peak | from f = 4 (28.89 kW vs 27.60; 36.12 kW at f = 5) | E-Q1-SWF (table) | not yet | 2026-11-16 |
| Members IR vs R under C along f; budget when C exceeds | 3 (f = 1.3) → 16 (f ≥ 2.25); 964.51 DKK at f = 0.88, 1135.12 at f = 0.8 | E-Q1-SWF (table) | not yet | 2026-11-16 |
| C meets the cap / I = R break-even in α | from α between 4.3 and 4.5 / I pays only below α ≈ 1.50 (between 1.25 and 1.5) | E-Q1-SWA (breakeven) | not yet | 2026-11-16 |
| Which classes C shifts as the cap tightens (load deviation per slope class, kWh) | In the order of the slopes. With a loose cap only L1 shifts, on the day-ahead prices (18.40 kWh for f ≥ 3.75; L2 0.48). L2 starts shifting more between f = 2.5 and 2.25 (0.48 → 3.18), L3 between f = 1.90 and 1.85 (0 → 0.47), L4 between f = 1.4 and 1.3 (0 → 0.42). L4 peaks at 6.39 kWh at f = 0.88 and is 0 for f ≤ 0.86, where C exceeds the cap; L3 peaks at 38.26 at f = 0.86 and falls to 22.66 at f = 0.8 | E-Q1-SWF (`load_deviation_kWh_slope_*`) | not yet | 2026-11-16 |
| Low penalties (C peak, energy above the cap, cost / I the same) | α = 0.25: 43.44 kW, 131.70 kWh, 319.77 DKK / 42.43 kW, 133.93 kWh, 322.59 DKK. α = 0.5: 27.60 kW (= R), 54.93 kWh, 345.03 / 27.60 kW, 64.02 kWh, 351.40. α = 1: 19.73 kW, 23.58 kWh, 362.48 / 21.68 kW, 43.77 kWh, 379.65. C exceeds by 0.21 kWh (peak 9.60 kW) from α = 3 to 4.3. C is cheaper than R at every α (by 78.47 DKK at 0.25, 26.08 from 4.5). I costs 523.01 DKK at α = 20 | E-Q1-SWA (table) | proposed 2026-11-17 (§1.5) | 2026-11-16 |
| Why C's peak exceeds R's with a loose cap | Discounted import price below the PV cost 1.41 when p_t < 1.285 (h0–7, h11–16, h23); full-tariff import price below it only when p_t < 0.91 (h3–4). C at f = 4: daily import 239.69 kWh, local cost 73.49 DKK (base: 180.08 kWh, 193.16 DKK). Cap not binding (f = 7): peak 43.44 kW, import 264.00 kWh, local cost 39.70 DKK | E-Q1-SWF (table), E-Q1-R (`hourly.csv`: `price`) | proposed 2026-11-17 (§1.5) | 2026-11-16 |
| C along β: hours the cap binds / load deviation | 16 h at β = 0 and 0.5, 18 h at 0.75 and 0.95 / 110.77 to 114.21 kWh | E-Q1-SWB (table) | proposed 2026-11-17 (§1.5) | 2026-11-16 |

## Q2 base case (d1, base community)

The results section of [Question2.md](Question2.md#10-results) collects the base case, the members and fees, the
hourly prices, the cap sensitivity and the indifference counts from these registered runs. Its tables were checked
against the saved Q2 CSV files on 2026-11-16 (no new model or validation run).

Gurobi settings: 6 threads, relative gap 1e-4, 600 s (D20). DP and DP^BB stop on the gap, so they repeat exactly.
Hard IR stops on the time limit without a solution; that outcome is the result. The fee step stops on the gap (it starts from DP^BB's optimal solution).

| Quantity | Value | Source | Report | Verified |
|---|---|---|---|---|
| DP cost vs C | 372.16 DKK = C (gap 6e-14 DKK); posted prices = C's internal prices in every hour | E-Q2-DP, E-Q2-VAL | not yet | 2026-11-16 |
| DP manager budget / IR vs R / vs I | 163.77 DKK (= C's rent, because DP returns C's prices: its search starts from C, D20; DP's budget is not unique) / 3 of 16 (= C) / 8 of 16 (= C) | E-Q2-DP, E-Q2-CMP | not yet | 2026-11-16 |
| DP total IR shortfall vs R | 149.92 DKK over 13 members | E-Q2-DP | not yet | 2026-11-16 |
| DP indifferent member-hours | 220. Marginal load class by congested hour: L4 in h11, L3 in h9–10 and h12–13, L2 in h14, L1 in h8; every load in h0–7 and h23 | E-Q2-DP (`member_hourly["indifferent"]`) | not yet | 2026-11-16 |
| DP^BB indifferent member-hours | 264 (DP: 220) | E-Q2-BB, E-Q2-VAL | not yet | 2026-11-16 |
| Indifferent member-hours by decision, DP / DP^BB | load 172 / 212, battery 120 / 144, solar 24 / 32 (a member-hour can count in several). No indifferent member in h17–19, h21, h22 (DP) / h19, h20 (DP^BB). Solar ties only in h5–7 (and h17 under DP^BB), where the price equals the solar cost 1.41 DKK/kWh | E-Q2-DP, E-Q2-BB (`member_hourly.csv`: `indifferent`) | not yet | 2026-11-16 |
| I shortfall vs R | 87.68 DKK over 13 members (all but C1_B, C1_PVB, C2_B) | E-Q2-CMP (`summary.csv`) | not yet | 2026-11-16 |
| DP^BB schedule against C | Local cost 195.98 vs 193.16 DKK, grid bill 176.20 vs 179.00, export 23.28 vs 21.95 kWh, L1 load deviation 59.05 vs 56.10 kWh, same daily import 180.08 kWh. In h20 every battery owner exports 0.75 kWh (6.00 vs 4.67 kWh in total), recharged in h15–16; about 1.5 kWh of load moves into h6–7 and 1.48 kWh more solar is used in h5–7 (one optimal schedule) | E-Q2-DP, E-Q2-BB (`summary.csv`, `member_hourly.csv`) | not yet | 2026-11-16 |
| Member cost change C → DP^BB, by asset class | none −0.02 to −0.03, PV −7.68, battery −12.79, PV + battery −20.45 DKK, at every slope; C1_PVB and C2_PVB are paid on balance (−4.23, −1.22 DKK) | E-Q2-CMP (`members.csv`) | not yet | 2026-11-16 |
| Fee step: share of the gain the payers keep | 23.6 % (the community's 26.06 DKK saving out of a 110.60 DKK total gain against R before the fees); gains after the fees from +0.04 (C4_PV) to +6.35 DKK (C1_PVB) | E-Q2-CMP (`members.csv`) | not yet | 2026-11-16 |
| DP model size / solve | 8512 variables, 6912 constraints, 2960 complementarity pairs / 0.1 s (start from C) | E-Q2-DP | not yet | 2026-11-16 |
| DP^BB cost vs C | 372.18 DKK, +0.022 DKK (gap 5.9e-5, so the optimum is within [372.16, 372.18]); budget 0.00, also against the bill rebuilt from the net demand (176.20 DKK; +5.5e-08); no hour imports and exports at once, no penalty. Solve 70 s with the exact bill (78 s in an earlier run; ≈ 270 s before D21); 8536 variables, 6937 constraints, 2960 KKT pairs + 48 meter SOS1 | E-Q2-BB, E-Q2-VAL | not yet | 2026-11-16 |
| DP^BB IR vs R; blocking members | 10 of 16; C1, C2, C3, C4, C3_B, C4_B short by 84.54 DKK in total (13.54, 16.16, 21.15, 23.15, 4.28, 6.28). The split between members is not unique (another run at the same welfare gave 84.93); the run with the exact bill gave the same 84.54 split. Not worse off than I: 10 of 16 (above their I cost: C1 8.53, C2 8.85, C3 8.53, C1_B 0.38, C2_B 0.97, C3_B 1.80) | E-Q2-BB, E-Q2-CMP | not yet | 2026-11-16 |
| DP^BB prices vs C's prices | The rent is returned in the export hours: price 12.50 DKK/kWh (= upper bound) in h19, where the community exports and every member sits at a bound | E-Q2-BB (hourly) | not yet | 2026-11-16 |
| Where the members' price sits, by the flow at the connection point (base) | C = DP: the cap sets the price (above the import price, cap value > 0) in h0–16 and h23 (import at the cap); the import price in h17 and h22 (import below the cap); the export price in h18–20 (export); a member sets it in h21 (no exchange, 1.895 DKK/kWh between the export and the import price). DP^BB posts C's prices in h0–14 and h23, a slightly higher price in h15–16 (1.91 vs 1.895, still at the cap), and in h17–22 a price outside what that hour's flow allows at the margin: 1.41 in h17 and h22 (below the import price while importing below the cap), 2.116, 12.50 and 8.78 in h18–20 (above the export price while exporting), 2.116 in h21 (above the import price with no exchange) | E-Q1-C, E-Q2-DP, E-Q2-BB (`hourly.csv`: `import`, `export`, `cap`, `price`, `internal_price`) | not yet | 2026-11-16 |
| Manager earnings per hour, C vs DP^BB | C keeps 163.77 DKK (= cap x cap value in every hour). DP^BB earns 164.04 DKK in h0–16 and h23 (as C, except +0.14 DKK in each of h15 and h16; corrected from 164.07), then pays out −121.20 DKK in h19, −40.09 DKK in h20 and −2.75 DKK in h17, h18 and h22: 0.00 over the day | E-Q2-BB, E-Q1-C (`hourly.csv`: `manager_earnings`) | not yet | 2026-11-16 |
| DP^BB,IR (hard) | No solution found within 600 s (neither shown feasible nor infeasible) | E-Q2-IR | not yet | 2026-11-15 |
| DP^BB,IR (hard, one uniform price) | No solution within 600 s in `question2_compare` too (started from DP^BB); feasibility unresolved, not proven infeasible | E-Q2-IR, E-Q2-CMP | not yet | 2026-11-16 |
| DP^BB,IR-fee: cost and IR | 372.18 DKK (= DP^BB: the aggregate condition does not bind, and started from DP^BB the solve returned DP^BB's solution); 16 of 16 members not worse off than R after the fees; 14 of 16 vs I (C1_B 3.03 and C2_B 1.53 DKK above their I cost, because they gain against R and pay fees of 2.65 and 0.55); budget 0.00 | E-Q2-CMP, E-Q2-FEE | not yet | 2026-11-16 |
| DP^BB,IR-fee: the fees | 84.54 DKK moved. Rebates: C1 13.54, C2 16.16, C3 21.15, C4 23.15, C3_B 4.28, C4_B 6.28. Payments: C1_PVB 20.60, C2_PVB 18.40, C3_PVB 14.57, C4_PVB 13.04, C1_PV 7.50, C2_PV 5.47, C1_B 2.65, C3_PV 1.65, C2_B 0.55, C4_PV 0.12 | E-Q2-CMP (`Q2/compare/d1/members.csv`) | not yet | 2026-11-16 |
| Three-step decomposition (value recovered = share of C's 26.08 DKK saving over R) | DP 100.00 % (cost +0.00 vs C); DP^BB 99.92 % (+0.02, the cost of budget balance); DP^BB,IR no solution in 600 s; DP^BB,IR-fee 99.92 % (+0.00 for IR with fees). Members not worse off than R: C 3, DP 3, DP^BB 10, fee step 16; than I: C 8, DP 8, DP^BB 10, fee step 14. Energy above the cap 0.00 kWh and peak 9.39 kW in every step | E-Q2-CMP (`Q2/compare/d1/summary.csv`) | not yet | 2026-11-16 |

## Q2 sensitivity to the cap (d1)

Source E-Q2-SWF (`results/Q2/sweeps/d1/cap.csv`), re-run 2026-11-16 with the fixes of R-Q2-046 (first run
2026-11-15); Report: not yet. Cap = f × E^R / 24 h, i.e. 9.39 kW × f / 1.3; every other term at the base value; 300 s
per MILP (D20). Status words, as the code writes them: *time limit* = best solution found when the time ran out,
with its gap; *no solution in time* = none found in 300 s, not proven infeasible; *infeasible* = proven (Gurobi's
"infeasible or unbounded" counts as infeasible, D20). DP = C at every f (cost and prices equal to 1e-4). Every solved
BB point has a budget of at most 5.5e-08 DKK against the bill rebuilt from the net demand, and the KKT residuals of
every solved step are at most 5.6e-10 (complementarity) and 7.4e-09 (strong duality). Outcomes stopped by the time
limit do not repeat: at f = 1.1 the first run found no DP^BB solution in 300 s, and the re-run found the one below.

Total cost (DKK); C's rent is C's manager budget at the same cap.

| f | Cap (kW) | R | I | C | C's rent | DP^BB | DP^BB,IR | DP^BB,IR-fee |
|---|---|---|---|---|---|---|---|---|
| 0.9 | 6.50 | 398.24 | 589.89 | 458.44 | 288.24 | 636.91: time limit, gap 0.28 (so between 458.44 = C and 636.91); 21.19 kWh above the cap, peak 13.20 kW | infeasible | infeasible |
| 1.1 | 7.95 | 398.24 | 522.12 | 406.19 | 230.54 | 487.28: time limit, gap 0.17 (so between 406.19 = C and 487.28); 8.38 kWh above the cap, peak 10.56 kW | infeasible | infeasible |
| 1.3 | 9.39 | 398.24 | 480.13 | 372.16 | 163.77 | 372.18 (+0.02) | no solution in time | 372.18 |
| 1.6 | 11.56 | 398.24 | 429.84 | 352.39 | 83.56 | 352.39 (+0.00) | no solution in time | 352.39 |
| 2.0 | 14.45 | 398.24 | 386.48 | 336.65 | 48.56 | 336.65 (+0.00) | 336.65 | 336.65 |
| 2.5 | 18.06 | 398.24 | 357.25 | 326.85 | 40.79 | 326.85 (+0.00) | 326.85 | 326.85 |
| 3.0 | 21.67 | 398.24 | 342.47 | 320.83 | 33.37 | 320.83 (+0.00) | 320.83 | 320.83 |

At f = 0.9 and 1.1 both IR steps are infeasible, as they must be: under budget balance the members together pay the
community's cost, which is at least C's (458.44 and 406.19 DKK), above Σ_n C^R_n = 398.24 DKK.

Members not worse off than R (shortfall vs R in DKK), and the blocking members under DP^BB.

| f | C | DP^BB | Blocking members under DP^BB | DP^BB,IR | DP^BB,IR-fee (after the fees; not worse off than I) |
|---|---|---|---|---|---|
| 0.9 | 1 (350.82) | 3 (243.10), time-limit solution | all but C1_PV, C1_PVB, C2_PVB | – | – |
| 1.1 | 2 (242.80) | 8 (155.84), time-limit solution | C1, C1_B, C2, C2_B, C3, C3_B, C4, C4_B (every member without PV) | – | – |
| 1.3 | 3 (149.92) | 10 (84.54) | C1, C2, C3, C4, C3_B, C4_B | – | 16 (14 vs I); 84.54 moved |
| 1.6 | 5 (45.15) | 10 (17.88) | C1, C2, C3, C4, C3_PV, C4_PV | – | 16 (15 vs I); 17.88 moved |
| 2.0 | 13 (1.30: C2, C3, C4) | 16 | none | 16 | 16 (12 vs I); nothing moved |
| 2.5 | 16 | 16 | none | 16 | 16 (11 vs I) |
| 3.0 | 16 | 16 | none | 16 | 16 (8 vs I) |

From f ≈ 1.85 individual contracts cost the community less than no contract (I 386.48, 357.25 and 342.47 DKK at
f = 2.0, 2.5 and 3.0, against R 398.24), so there I is the community's outside option (D18). Against I, DP^BB,
DP^BB,IR and the fee step leave 12, 11 and 8 of 16 members not worse off at f = 2.0, 2.5 and 3.0 (C: 9, 8 and 5).

## Figures

| Figure | Command | File | Report |
|---|---|---|---|
| R, I, C: import at the DSO meter vs the cap. The table also splits the day's costs into "Members' costs" (local cost + what each member pays), "Manager keeps" (the manager's budget; "-" for R and I) and "Community cost" (local costs + grid bill = total economic cost): members' costs = community cost + manager keeps. R 398.24 / - / 398.24, I 480.13 / - / 480.13, C 535.93 / 163.77 / 372.16 DKK. **To regenerate** (headers changed 2026-11-16 after the 19:16 run) | `python main.py --question question1_{base,individual,community} --visuals` | `results/Q1/{R,I,C}/d1/imports_vs_cap.png` | not yet |
| R, I, C: every member's daily cost, daily import (C: positive net demand behind the shared meter, not a DSO-meter import) and load deviation; for I also its own cap, the hours above it and the import above it. Per-member flows and deviations are those of the returned optimal schedule (D13). Generated by the user 2026-11-16 19:16; checked: the per-member deviations add up to `load_deviation_kWh` in `summary.csv` (R 13.80, I 116.88, C 111.26 kWh), and I's import above the members' own caps adds up to `penalised_excess_kWh` (4.29 kWh; 3 h for each member without assets, 1 h for each PV-only member, none for the battery owners) | `python main.py --question question1_{base,individual,community} --visuals` | `results/Q1/{R,I,C}/d1/members.png` (values in `members.csv`: `total_cost`, `import`, `load_deviation_kWh`; I: `cap_kW`, `hours_above_cap`, `energy_above_cap`) | not yet |
| C: internal price and value of the cap | `python main.py --question question1_community --visuals` | `results/Q1/C/d1/prices.png` | not yet |
| Member costs under R, I and C | `python main.py --question question1_compare --visuals` | `results/Q1/compare/d1/member_costs.png` | not yet |
| DP variants: import vs cap (same table columns as in Q1; the saved files predate them); posted price and manager earnings per hour, with C in grey | `python main.py --question question2_dp[_bb[_ir[_fee]]] --visuals` | `results/Q2/<variant>/d1/{imports_vs_cap,prices}.png` | not yet |
| Member benefit against R under C and the pricing steps, with totals | `python main.py --question question2_compare --visuals` | `results/Q2/compare/d1/member_benefits.png` | not yet |
| Pricing steps along the cap: total cost and members not worse off than R; hollow marker = best solution at the time limit (with its gap), band "no solution": × proven infeasible, ? none found in time | `python main.py --question question2_sweep_cap --visuals` | `results/Q2/sweeps/d1/cap.png` | not yet |
| Sweep β (cost), f and α (cost, energy above the cap, peak; α on a log axis). `penalty.png` added 2026-11-18, **to generate** | `python main.py --question question1_sweep_{discount,cap,penalty} --visuals` | `results/Q1/sweeps/d1/{discount,cap,penalty}.png` | not yet |

The slope × asset benefit matrix and the hourly congestion rent are report tables, not figures.

## Hypotheses and outcomes

Each hypothesis was written in PLAN.md before its experiment ran (the assignment requires this); it moves here,
with the outcome, once the experiment has run. Hypotheses of experiments that have not run yet stay in PLAN.md.

| Hypothesis (recorded before the run) | Outcome |
|---|---|
| **H-β** (2026-11-04): R is flat without a contract. I and C costs fall roughly linearly with β. C beats R above a break-even β in (0, 0.75); I beats R only near β = 1, or never. DSO metrics barely change with β | Confirmed for the break-evens and the DSO metrics (the shape of the cost curves is not registered): C = R at β* ≈ 0.48; I never beats R on the grid (458.05 DKK at β = 1 vs 398.24); peak and exceedance of C and I are the same at every β (E-Q1-SWB) |
| **H-cap** (2026-11-04, f from 0.8 to 5): tighter caps raise I and C costs. C keeps import at the cap until its flexibility is used up, then pays penalties. I exceeds earlier, because individual caps cannot be pooled. As the cap loosens, C tends to its no-cap solution; R's exceedance grows as the cap tightens | Confirmed: C meets the cap from f between 0.88 and 0.90 and exceeds below; I meets it only from f between 2.25 and 2.5; C's cap stops binding at f = 6.0, where its cost equals the no-cap cost of 302.91 DKK (E-Q1-SWF) |
| **H-α** (2026-11-04, α from 0.25 to 20): below the largest hourly cap rent, C pays penalties instead of shifting; above that threshold, a higher α changes nothing | Consistent: C meets the cap from α between 4.3 and 4.5, just above C's largest cap value plus the import tariff (4.185 + 0.125 = 4.31 DKK/kWh) (E-Q1-SWA) |
| **H-DP** (2026-11-15): DP reproduces C's welfare exactly; C's prices support its schedule under optimistic member responses; without BB the manager's budget is about C's congestion rent | Confirmed: DP = C to 1.7e-13 DKK, posted prices = C's internal prices in every hour, budget 163.77 DKK = C's rent (at C's prices, which DP returns because its search starts from C; DP's budget is not unique) (E-Q2-DP, E-Q2-VAL) |
| **H-BB** (2026-11-15): BB is feasible with a small positive welfare cost; lower prices return the rent, limited by the PV owners | Cost confirmed: +0.022 DKK against C. Mechanism different: the rent is returned through *high* prices in the export hours (12.50 DKK/kWh in h19), which pay the exporting members (E-Q2-BB) |
| **H-IR** (2026-11-15): uniform-price IR may be hard, because the community's gain over R is small; the blockers are stiff members without assets | No solution within 600 s (unresolved, not proven infeasible). Under DP^BB the blockers are C1–C4 (no assets) and C3_B, C4_B (batteries, stiff slopes) (E-Q2-IR, E-Q2-BB). Re-verified with the exact bill (E-Q2-CMP, 2026-11-16) |
| **H-fee**, base case (2026-11-15): fixed fees make everybody IR at no welfare cost beyond BB, moving about 84.5 DKK from gaining asset owners to worse-off members | Confirmed: 16 of 16 members not worse off than R, cost = DP^BB's, 84.54 DKK of rebates paid mostly by the PV and PV + battery owners (E-Q2-CMP). Re-verified with the exact bill (2026-11-16). The cap part: H-fee (cap) below |
| **H-exact**, base case (2026-11-15): with the exact bill (D21), DP^BB's cost stays within 0.02 DKK of 372.18 and its budget against the rebuilt bill is zero | Confirmed: 372.18 DKK, budget +5.5e-08 DKK against the rebuilt bill, same members short by the same 84.54 DKK; solve 78 s (E-Q2-BB, E-Q2-VAL). The tight-cap part: H-cap-BB below |
| **H-cap-BB** (2026-11-15, f from 0.9 to 3.0): budget balance costs little while payments in the export hours can return the rent. At tight caps (f ≤ 1.0) that is not enough, so DP^BB must distort prices: clearly dearer than C, or no solution | Confirmed, with the threshold above f = 1.0: BB costs 0.00 DKK from f = 1.6 and 0.02 at 1.3. At f = 1.1 (C's rent 230.54 DKK) the best solution found costs 487.28 DKK, 81.10 above C (gap 0.17; the first run found none in 300 s), and imports 8.38 kWh above the cap. At f = 0.9 (rent 288.24) it costs 636.91 DKK, 178.48 above C (gap 0.28), and imports 21.19 kWh above the cap. Neither is proven optimal: the best bound is C's cost at both. The limit is consistent with the price ceiling p + α: at the base export volume the export hours can return about 235 DKK (R-Q2-045) (E-Q2-SWF) |
| **H-cap-IR** (2026-11-15): one uniform price makes everybody not worse off than R only for loose caps; below a threshold, expected under f = 2.25, the members without assets block | Partly confirmed. A uniform price meets BB and IR from f = 2.0, at C's cost (DP^BB already leaves nobody worse off there), so the threshold lies between 1.6 and 2.0, below the expected 2.25. At f = 1.3 and 1.6 none was found in 300 s (not proven infeasible, R-Q2-044); at 0.9 and 1.1 it is proven infeasible (C costs more than R). Under DP^BB the four members without assets are short at every cap where some member is short, joined by C3_B, C4_B (1.3), by C3_PV, C4_PV (1.6), and by all four battery-only members (1.1). Where it is met (f ≥ 2.0), I already costs the community less than R, and against I the uniform price leaves only 12, 11 and 8 of 16 members not worse off (D18) (E-Q2-SWF) |
| **H-fee (cap)** (2026-11-15): with fees, everybody is not worse off exactly where the community as a whole beats R, from about f = 1.14 (the Q1 break-even of C against R) | Confirmed on the grid: 16 of 16 not worse off than R at every f ≥ 1.3, at DP^BB's cost (step cost 0.00), moving 84.54 DKK at f = 1.3, 17.88 at 1.6 and nothing from 2.0. Proven infeasible at f = 0.9 and 1.1, where C (458.44 and 406.19) costs more than R (398.24). The grid has no point between 1.1 and 1.3, so only the Q1 break-even f ≈ 1.14 places the threshold. Against I the fee step leaves 14, 15, 12, 11 and 8 of 16 not worse off at f = 1.3 … 3.0; from f ≈ 1.85 I is the community's outside option (D18) (E-Q2-SWF) |

## Q3 scenario sets

| Set | N | Seed | Hyper-parameters | File |
|---|---|---|---|---|
| _none yet_ | | | | |
