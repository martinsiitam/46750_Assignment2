# 46750 Assignment 2: An Energy Community Providing Grid Services (group 4)

Code for the report of Martin Siitam and Francisco Melo Parente (DTU 46750, autumn 2026). Each experiment in the
report runs with one command. Repository: <https://github.com/martinsiitam/46750_Assignment2>

## Setup

Requires Python ≥ 3.11 (tested with 3.13 and gurobipy 13.0).

```bash
pip install -r requirements.txt        # or: conda env create -f environment.yaml && conda activate 46750-a2
```

A **Gurobi academic licence** is required for every question. The 16-member models exceed the size limit of the
licence that ships with `gurobipy`. Activate the [academic licence](https://www.gurobi.com/academia/academic-program-and-licenses/)
with `grbgetkey <key>`, on the DTU network or VPN.

Check the installation with `python main.py`, which prints the base case.

## Experiments

Run from the repository root. The defaults are the base case: community `base`, day `d1`.

| Report | Command |
|---|---|
| §1.1: model R (no contract) | `python main.py --question question1_base` |
| §1.2: model I (individual contracts) | `python main.py --question question1_individual` |
| §1.3: model C (community contract) | `python main.py --question question1_community` |
| §1.3–1.4: R vs I vs C, settlement by consumer type | `python main.py --question question1_compare` |
| §1.5: sensitivity to discount β | `python main.py --question question1_sweep_discount` |
| §1.5: sensitivity to cap tightness f | `python main.py --question question1_sweep_cap` |
| §1.5: sensitivity to penalty α | `python main.py --question question1_sweep_penalty` |
| Validation of Q1 (C without cap and discount = R) | `python main.py --question validate_q1` |
| §2: model DP (posted prices, cap only) | `python main.py --question question2_dp` |
| §2: DP^BB (+ budget balance) | `python main.py --question question2_dp_bb` |
| §2: DP^BB,IR (+ individual rationality vs R, one uniform price) | `python main.py --question question2_dp_bb_ir` |
| §2: DP^BB,IR-fee (+ individual rationality, with a fixed daily fee per member) | `python main.py --question question2_dp_bb_ir_fee` |
| §2: the pricing steps against R, I and C (about 15 min) | `python main.py --question question2_compare` |
| §2: the pricing steps along the cap factor f (about 1 h) | `python main.py --question question2_sweep_cap` |
| Validation of Q2 (DP = C, KKT residuals, indifferent hours) | `python main.py --question validate_q2` |
| Q3 | not implemented yet |

Options:
- `--visuals` also saves the figures (PNG).
- `--no-show` saves them without opening windows.
- `--day d1…d7` runs another day.
- `--members` prints the member inputs.
- `--demo` runs the starter scenario-generation demo.
- `--community <name>` loads another member mix (its cap and shares must then be recomputed from its own R,
  assignment Table 11a).

Outputs go to `results/<question>/<model or experiment>/<day>/`, for example `results/Q1/C/d1/`. The folders are
created on the first run. For a community other than the base one, the day folder is `<community>_<day>`.

| Folder | Content |
|---|---|
| `Q1/R/`, `Q1/I/`, `Q1/C/` | `summary.csv`, `members.csv`, `hourly.csv`; with `--visuals` `imports_vs_cap.png` (C also `prices.png`) |
| `Q1/compare/` | `summary.csv` (Table 5 and the settlement totals), `members.csv`; with `--visuals` `member_costs.png` |
| `Q1/sweeps/` | `<sweep>.csv`, `<sweep>_breakeven.csv`; with `--visuals` `discount.png`, `cap.png` (the penalty sweep is a check, table only) |
| `Q2/DP/`, `Q2/DP_BB/`, `Q2/DP_BB_IR/`, `Q2/DP_BB_IR_fee/` | `summary.csv`, `members.csv`, `hourly.csv`, `indifferent_hours.csv`; with `--visuals` `imports_vs_cap.png` and `prices.png` (posted price and the manager's hourly earnings, with C in grey for comparison). The fee variant's `members.csv` also has each member's `fee` and `cost_after_fee`. A variant without a solution leaves only a `summary.csv` that states why (infeasible, or nothing found within the time limit) |
| `Q2/compare/` | `summary.csv` (one row per model: cost, cost of each step, value recovered, budget, members not worse off than R and I, their total shortfall and who they are, solve status; for the fee step, after the fees), `members.csv`; with `--visuals` `member_benefits.png` |
| `Q2/sweeps/` | `cap.csv` (one row per cap factor and model, with the solve status); with `--visuals` `cap.png` |

For C and the DP variants, `hourly.csv` also holds the manager's earnings in every hour (`payments`, `grid_bill`,
`manager_earnings` = payments - grid bill), which add up to the daily `manager_budget` in `summary.csv`, and
`price_position`: whether the members' price is at the import price, at the export price, above the import price
(in C exactly when the cap binds) or between the two.

Nothing is written until a command is run; `results/` is not part of the repository.

Units: kWh (Δt = 1 h, so kWh/h = kW) and DKK. Costs are positive.

## Validation

The two validation commands run exactly the checks the assignment requires (Table 12). Each prints PASS or FAIL and
exits with code 1 on a failure.

| Command | Verifies |
|---|---|
| `validate_q1` | C without cap and discount, with tariffs on each member's own flows, reproduces R (total and per member) |
| `validate_q2` | DP reproduces C; C's internal prices, posted as fixed prices, reproduce C; the complementarity and strong-duality residuals of the KKT reformulation are zero (DP and DP^BB); the number of indifferent member-hours; DP^BB's budget is balanced against the grid bill rebuilt from the net demand |

## Code

`main.py` is the command line, with one `--question` per experiment. Everything else is in `src/`;
[src/README.md](src/README.md) explains in plain words what each file does and lists the models with their full
names. The figures use those full names (for example "No contract" for R); the code and the CSV files use the short
names.

The input data in `data/` is used unchanged. Variations are built in code. The file formats are described in
[README_initial.md](README_initial.md).

## Reproducibility

- Question 1 contains only linear programs. Several of them have more than one optimal schedule: the costs are
  unique (total, and per member under R and I), the flows are not. The reported schedule is the one Gurobi returns.
- The Question 2 models are MILPs (Gurobi SOS1, relative MIP gap 1e-4, 6 threads, time limit 600 s per solve),
  started from C's solution at the same contract terms. A solve that stops on the gap is repeatable; one that stops
  on the time limit prints a warning with its gap.
- Sweep break-evens are read from the grid (linear interpolation between the two grid points around a change), so
  they are approximate; `*_breakeven.csv` gives the bracket.
- `Model too large for size-limited license` means the academic licence is not active.
