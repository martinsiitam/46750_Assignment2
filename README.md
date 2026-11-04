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
| §1.3–1.4: R vs I vs C, settlement | `python main.py --question question1_compare` |
| §1.5: sensitivity to discount β | `python main.py --question question1_sweep_discount` |
| §1.5: sensitivity to cap tightness f | `python main.py --question question1_sweep_cap` |
| §1.5: sensitivity to penalty α | `python main.py --question question1_sweep_penalty` |
| Validation of the Q1 models | `python main.py --question validate_q1` |
| Q2, Q3 | not implemented yet |

Options:
- `--visuals` also saves the figures (PDF and PNG).
- `--no-show` saves them without opening windows.
- `--day d1…d7` runs another day.
- `--members` prints the member inputs.
- `--demo` runs the starter scenario-generation demo.
- `--community <name>` loads another member mix; I and C reject it until its cap and shares are recomputed
  from its own R (assignment Table 11a).

Outputs go to `results/<community>/<day>/`, which is created on the first run:

| Folder | Content |
|---|---|
| `./` | `q1_<M>_{summary,members,hourly,member_hourly}.csv` per model (`<M>` = R, I, C) |
| `figures/` | `q1_<M>_{imports_vs_cap,prices,costs,load_shift}` |
| `compare/` | `q1_compare_{summary,scalars,members,by_type,rent}.csv`; `figures/q1_compare_benefits` |
| `sweeps/` | `q1_sweep_<name>{,_members,_breakeven}.csv`; `figures/q1_sweep_<name>` |

Units: kWh (Δt = 1 h, so kWh/h = kW) and DKK. Costs are positive.

## Validation

`validate_q1` prints PASS/FAIL per check and exits with code 1 on any failure.

| Check | Verifies |
|---|---|
| V1 | The base-case numbers in the report are reproduced (base/d1 only) |
| V2 | C without cap and discount, with tariffs on the members' own flows, equals R |
| V3 | Accounting identities (objective, settlement) |
| V4 | C never costs more than I |
| V5 | The contract file's cap shares are compatible with an optimal R schedule |
| V6 | A non-binding cap changes nothing; the penalty applies only above the cap |
| V7 | The internal price lies between the export price and the penalised import price |
| V8 | Invalid contract terms are rejected |
| V9 | The member-level results quoted in the report are reproduced (base/d1 only) |
| V10 | The manager's budget equals the congestion rent, also with a tie-break stage |
| V11 | A member mix without a recomputed cap and shares is rejected by I and C |

## Code

```
main.py                     command line, one --question per experiment
src/models/config.py        model switches (metering, contract, tariffs, cap); named models R, I, C
src/models/dispatch.py      one LP for every configuration
src/models/member.py        constraints of one member (load, PV, battery)
src/compare.py              R vs I vs C comparison and settlement
src/experiments.py          contract sweeps; metric definitions in the docstring
src/validation.py           checks V1–V11
src/plotting.py, results.py figures, console tables
src/data_loader.py          starter package: data loading
src/scenario_generation.py  starter package: Question 3 scenarios
```

The input data in `data/` is used unchanged. Variations are built in code. The file formats are described in
[README_initial.md](README_initial.md).

## Reproducibility

- Question 1 contains only linear programs, with no randomness.
- Several of these LPs have more than one optimal schedule. Optimal economic costs (total, and per member under R
  and I) are unique; flows in general are not.
- Where several schedules are optimal, flows are selected deterministically without changing costs: R takes the
  least energy above the cap; in the sweeps, I and C take the least gross exchange. Settlement prices always
  come from the economic optimum.
- Sweep thresholds are bisected on fresh solves and are approximate; `*_breakeven.csv` gives the bracket and the
  solved endpoints where the condition holds and fails.
- C's internal prices are not unique; V9 checks the member costs quoted in the report.
- `Model too large for size-limited license` means the academic licence is not active.
