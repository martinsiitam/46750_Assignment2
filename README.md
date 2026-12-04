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
| §3.3: SDP, stochastic dynamic pricing on 3 scenarios, budget balanced on average within ±2 DKK (at most 10 min) | `python main.py --question question3_sdp --n_scenarios 3` |
| §3.3: SDP with exact budget balance on average | `python main.py --question question3_sdp --n_scenarios 3 --budget_slack 0` |
| §3.3: SDP on 1 scenario: reproduces DP^det with exact balance, lies between C and DP^det with the slack (validation) | `python main.py --question question3_sdp --n_scenarios 1`, with or without `--budget_slack 0` |
| §3.4: SDP^CC, at most a share ε of the training scenarios with a budget deficit or a surplus above 2 DKK | `python main.py --question question3_sdp_cc --n_scenarios 3 --epsilon 1/3` |
| §3.4: SDP^CVaR, expected cost and CVaR5 weighted by λ | `python main.py --question question3_sdp_cvar --n_scenarios 3 --cvar_weight 1/2` |
| §3.2–3.4: replay a policy's prices on its training scenarios | `python main.py --replay question3_sdp --n_scenarios 3`; the same with `question3_dp_det`, and with the options of the run, e.g. `--replay question3_sdp_cc --n_scenarios 3 --epsilon 1/3` |
| §3.2–3.4: replay a policy's prices on 100 unseen scenarios | the same with `--replay_set out_of_sample`, e.g. `python main.py --replay question3_dp_det --replay_set out_of_sample` |
| §3.3–3.5: every saved policy trained on 3 scenarios side by side, the N study and the three figures (solves nothing) | `python main.py --q3_compare --n_scenarios 3 --visuals` |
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

### Question 3: scenarios, SDP models and replays

Question 3 uses day d1. In a scenario every member gets its own θ in [0.8, 1.2], drawn by the generator given with
the assignment (`src/scenario_generation.py`). θ is an exponent on the member's hourly reference factor ρ_t in [0, 1]:
the reference load becomes the maximum load times ρ_t^θ. The daily minimum energy and the hourly load bounds follow
the new reference load. All scenarios of a set are equally likely.
- **Training (in-sample) sets:** seed 1, with N = 1 (θ = 1, the expected preferences) to 5 scenarios. The sets are
  nested: N = 3 is the first three scenarios of N = 5.
- **Unseen (out-of-sample) set:** seed 2, 100 scenarios, the same for every policy.
- **The scenarios used** are saved in `results/Q3/scenarios/d1/`, one row per scenario and member, with θ and the
  24 hourly reference loads: `in_sample_N<n>.csv` for every training set used (N = 1 is the SDP validation) and
  `out_of_sample.csv` for the unseen set. Each file records the NumPy version, because the draws come from NumPy's
  Beta generator.

The three SDP models are one model with settings. In all three the members' payments cover the grid bill on average
over the training scenarios, within ±δ DKK. δ is the global parameter `BUDGET_BALANCE_SLACK_DKK` in
`src/models/config.py`: 2 DKK, about 1 % of the daily grid bill. Only Question 3 reads it; Question 2 keeps exact
balance. `--budget_slack` sets δ for one run, and `--budget_slack 0` is exact balance.
- **SDP^CC** adds that at most ⌊εN⌋ training scenarios may end outside the band [−δ, δ] DKK: with a budget
  deficit bigger than δ, or with a surplus above δ. The members then neither leave the manager short  by more than -δ nor
  overpay by more than δ, except in those scenarios.
- **SDP^CVaR** minimises (1 − λ) · expected cost + λ · CVaR5 of the training scenarios' costs. With N ≤ 20 equally
  likely scenarios, CVaR5 is the cost of the costliest scenario.
- ε and λ are exact fractions in [0, 1], such as `1/3` or `0.5`, so ⌊εN⌋ is exact.
- **Folders:** the settings name the folder, e.g. `SDP` (exact balance), `SDP_slack2`, `SDP_CC_eps1of3_slack2`,
  `SDP_CVaR_lam1of2_slack2`. A replay takes the same options as the run, and refuses a folder whose summary holds
  other settings or another training set, or whose `hourly.csv` holds other prices than the ones its summary
  validated (`price_id`).
- **Starts:** base SDP starts from DP^det's saved prices. SDP^CC and SDP^CVaR start from base SDP's prices at the
  same N and δ when those are saved and passed their checks, otherwise from DP^det's. The summary records the start.
- **Validation:** at N = 1 the run checks its proven cost interval and saves the verdict as `baseline_check`; only
  "passed" can be replayed. With exact balance the model is DP^det, so its interval must overlap DP^det's proven
  interval (DP^det solved to optimality). With the slack it relaxes DP^det, so its cost may be lower: its interval
  must overlap [C's cost, DP^det's cost].
- **Exit status:** an SDP run exits with 1 when it finds no solution, when a training check fails, or when an N = 1
  run does not pass its baseline check; with 0 only for prices that can be replayed.

A replay (`--replay`) solves nothing new for the manager. It takes a policy's saved prices and, in every scenario,
lets every member react to them. A member often has several equally cheap schedules, so two outcomes are reported:
- **own choice:** every member picks alone, among its cheapest schedules, the one that changes its demand least;
- **coordinated:** among the members' cheapest schedules, the one best for the community, which the pricing models
  assume.

Outputs:
- `results/Q3/<SDP folder>/d1_N<n>/`: `summary.csv` (settings, status, MIP gap, expected cost, time to the first
  solution, start and training checks), `hourly.csv` (the posted prices), `scenarios.csv` and `members.csv` (every
  training scenario and member), and `gurobi.log` (the solver's log). `cost_lower_bound` is a lower bound on the
  expected cost; for SDP^CVaR with λ > 0 and N > 1 it is empty, because the solver's bound (`objective_bound`) then
  bounds the mix of expected cost and CVaR5, not the expected cost.
- `replay_in_sample*.csv` go to the SDP model's folder, and for DP^det to `results/Q3/DP_det/d1_N<n>/`.
  `replay_out_of_sample*.csv` go next to the policy's prices, in `results/Q3/DP_det/d1/` or
  `results/Q3/<SDP folder>/d1_N<n>/`. Each replay gives one row per scenario and outcome, one row per member, and a
  summary (expected cost, quantiles, CVaR5, budget deficits and surpluses above 2 DKK, cap exceedance, members
  worse off than with no contract).
- `results/Q3/compare/d1/` (`--q3_compare`): `policies_N<n>.csv` (every policy trained on n scenarios: its training
  result and both replays, under both outcomes, with its target, solver status and size), `paired_N<n>.csv` (every
  SDP model minus DP^det on the same 100 unseen scenarios, with a 95 % interval) and `n_study.csv` (base SDP at every
  saved N). A policy enters only when its replays would accept it; anything left out is listed with the reason. With
  `--visuals`: `n_study.png`, `sensitivity_N<n>.png` and `cost_distribution_N<n>.png`.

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
- SDP, SDP^CC and SDP^CVaR (Question 3) are MILPs with the same solver settings as Question 2 and Gurobi 13.0.1
  (`gurobi_version` in their `summary.csv`). `--time_limit` (default 600 s) and `--mip_focus` (0 or 1, default 0)
  change them. They start from saved prices (see Question 3 above), so run `question3_dp_det` first; without a start
  they solve from nothing. The size grows linearly with N: 8,536 variables and 3,008 SOS1 pairs at N = 1, 25,560 and
  9,024 at N = 3. A budget slack above 0 adds one constraint. SDP^CC adds one binary and two indicator constraints
  per scenario, plus one constraint on their count; SDP^CVaR one variable and one constraint per scenario, plus one
  variable.
- SDP solve times on d1, with exact budget balance (`--budget_slack 0`):
  - N = 1: 0.3 s. It returns DP^det's prices and cost, because the start is already optimal.
  - N = 3: stopped at the 600 s time limit with a MIP gap of 0.25% (cost 368.36 DKK, lower bound 367.43 DKK). For
    its first 7.5 minutes it shared the computer with another solve, so a fresh run can end with a smaller gap and
    other prices.
  - N = 5: no solution within 600 s, with MIPFocus 0 or 1. DP^det's prices cannot balance the budget on average over
    these 5 scenarios, so they give no starting point. `results/Q3/SDP/d1_N5/summary.csv` records only the status.
- SDP solve times on d1 within ±2 DKK (the default slack), each started from DP^det's prices:
  - N = 1: 0.3 s, optimal.
  - N = 2: stopped at 600 s with a MIP gap of 0.02 %, first solution after 0.3 s. For its first 8 minutes it shared
    the computer with another solve.
  - N = 3: stopped at 600 s with a MIP gap of 0.11 %, first solution after 0.9 s.
  - N = 4: stopped at 600 s with a MIP gap of 0.35 %; the first solution came only after 356 s.
  - N = 5: no solution within 600 s.
- The `summary.csv` of an SDP model holds its training checks (`training_checks_ok`): every member's schedule is
  optimal for it, the expected budget lies within ±δ, and the solver's objective and grid bill match the values
  rebuilt from the schedules. SDP^CC also checks the number of training scenarios outside its band. For SDP^CVaR the
  solver's risk objective may lie above the rebuilt one at a time-limit solution (`cvar_epigraph_slack`), never below.
  The replay refuses prices whose checks failed. Every replay records `price_id`, a short fingerprint of the prices it
  used.
- A replay takes about 0.2 s per scenario (22 s for the 100 unseen scenarios). Its member problems are linear and
  quadratic programs, so it is repeatable.
