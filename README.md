# 46750 Assignment 2: An Energy Community Providing Grid Services (group 4)

Code for the report of Martin Siitam and Francisco Melo Parente (DTU 46750, autumn 2026). Each experiment in the
report runs with one command. Repository: <https://github.com/martinsiitam/46750_Assignment2>

## Setup

Requires Python ≥ 3.11 (tested with 3.13 and gurobipy 13.0).

```bash
pip install -r requirements.txt        # or: conda env create -f environment.yaml && conda activate 46750-a2
```

A **Gurobi academic licence** is required: the 16-member models exceed the size limit of the licence that ships
with `gurobipy`. Activate the [academic licence](https://www.gurobi.com/academia/academic-program-and-licenses/)
with `grbgetkey <key>`, on the DTU network or VPN. The error `Model too large for size-limited license` means it is
not active.

Check the installation with `python main.py`, which prints the base case.

## Experiments

Run from the repository root. The defaults are the base case: community `base`, day `d1`.

| Report | Command |
|---|---|
| §1.1: model R (no contract) | `python main.py --question question1_base` |
| §1.2: model I (individual contracts) | `python main.py --question question1_individual` |
| §1.3: model C (community contract) | `python main.py --question question1_community` |
| §1.3–1.4: R vs I vs C | `python main.py --question question1_compare` |
| §1.5: sensitivity to discount β, cap f, penalty α | `python main.py --question question1_sweep_discount` (`_cap`, `_penalty`) |
| §1.6: rebates settled daily and over the week | `python main.py --weekly_rebates` (after `question1_compare` on d1…d7) |
| §2: model DP (posted prices, cap only) | `python main.py --question question2_dp` |
| §2: DP^BB (+ budget balance) | `python main.py --question question2_dp_bb` |
| §2: DP^BB,IR (+ individual rationality, one uniform price) | `python main.py --question question2_dp_bb_ir` |
| §2: DP^BB,IR-fee (+ individual rationality, fixed fee per member) | `python main.py --question question2_dp_bb_ir_fee` |
| §2: the pricing steps against R, I and C (about 15 min) | `python main.py --question question2_compare` |
| §2: the pricing steps along the cap factor f (about 25 min) | `python main.py --question question2_sweep_cap` |
| §3.2: DP^det, the deterministic baseline (DP^BB at θ = 1) | `python main.py --question question3_dp_det` |
| Validation | `python main.py --question validate_q1` / `validate_q2` |

The analysis of the individual members uses one day per question: day 1 for Question 1 and day 7 for Question 2.
On day 1 not every Question 2 model solves in time (DP^BB,IR finds no solution within the time limit); on day 7
every model returns a solution. The Question 2 commands therefore take `--day d7` for the report, for example
`python main.py --question question2_compare --day d7 --visuals`. The comparisons over the week use all seven days.

Options:
- `--day d1…d7` runs another day.
- `--visuals` also saves the figures; `--no-show` saves them without opening windows.
- `--days_comparison` (with the `--question` of one model) solves nothing: it draws the days already saved for that
  model side by side. Add `--compare_with <one or more other models>` to draw them in the same figure, e.g.
  `python main.py --question question1_base --days_comparison --compare_with question1_individual question1_community`.
- `--days_above_cap <models>` draws the hours and peak import above the cap of several models on every saved day.
- `--member_savings <baseline> <models>` draws every member's saving against the baseline under the other models,
  on the saved `--day`.
- `--member_flows <model>` draws every member's import, export, PV production and battery charge and discharge in
  every hour of the saved `--day`, e.g. `python main.py --member_flows question2_dp_bb --day d7`.
- `--weekly_rebates` solves nothing: from the saved `question1_compare` results of all seven days it computes the
  rebates that bring every member back to its cheaper alternative (R or I), settled each day and once over the week.
- `--members` prints every member's input data; `--demo` runs the scenario demo given with the assignment.

Outputs go to `results/<question>/<model or experiment>/<day>/`, for example `results/Q1/C/d1/` (`summary.csv`,
`members.csv`, `hourly.csv`, `member_hourly.csv` and, with `--visuals`, the figures). The model comparisons and
`--member_savings` go to `results/<question>/compare/<day>/`, `--member_flows` to the model's day folder, the sweeps to `results/<question>/sweeps/<day>/`.
A days comparison of one model goes to `results/<question>/<model>/days/`; one of several models,
`--days_above_cap` and `--weekly_rebates`, to `results/<question>/compare/days/`. The results used in the report are saved in the
repository; running a command overwrites its folder.
DP^det of Question 3 goes to `results/Q3/DP_det/<day>/`, with the same files as DP^BB.

Units: kWh (Δt = 1 h) and DKK. Costs are positive.

## Code

`main.py` is the command line. Everything else is in `src/`; [src/README.md](src/README.md) explains what each file
does. The input data in `data/` is used unchanged; its formats are described in [README_initial.md](README_initial.md).

## Reproducibility

- The Question 1 models are linear programs: the costs are unique, the schedules may not be.
- The Question 2 models are MILPs (Gurobi, relative MIP gap 1e-4, 14 threads, time limit 600 s per solve and 300 s
  in the cap sweep). A solve that stops at the time limit prints a warning with its gap and is not exactly
  repeatable. A model without a solution saves only its status in `summary.csv`; for DP^BB,IR the prices closest to
  individual rationality are saved instead.
- On day 7, DP^BB, DP^BB,IR and DP^BB,IR-fee all stopped at the time limit with a MIP gap of 0.18% (see
  `status` and `mip_gap` in their `summary.csv`). The saved DP^BB,IR result was run with a longer time limit
  (`solve_time_s` 6,511 s); a fresh run stops at 600 s and can return a different schedule.
- DP^det (Question 3) is DP^BB on the same data, so its `total_cost` equals that of `results/Q2/DP_BB/<day>/`
  within the MIP gap; its prices and schedule may differ, because they are not unique.
