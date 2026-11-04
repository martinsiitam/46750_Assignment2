# AGENTS.md — instructions for AI agents (Claude, ChatGPT/Codex, …)

This file is the **single source of truth** for any AI agent working in this repository.
`CLAUDE.md` imports it; other tools read it directly. If you change a rule, change it here.

## 1. Project in one paragraph

DTU course 46750 *Optimization in Modern Power Systems*, **Assignment 2: An Energy Community
Providing Grid Services** (group 4: Martin Siitam, Francisco Melo Parente). Deadline
**Fri 4 Dec 2026, 23:59**. Sixteen flexible prosumers (4 disutility slopes × 4 asset classes) behind
one feeder; a DSO offers a capacity-limitation contract (cap `P̄^DSO`, penalty `α^DSO`, tariff
discount `β^DSO`). Q1 compares no contract `R`, individual contracts `I`, central community
dispatch `C`. Q2 builds the bilevel dynamic-pricing model `DP` (KKT/strong duality → MILP) with
budget balance and individual rationality. Q3 makes `DP` stochastic (`SDP^E`, CVaR, chance
constraint `SDP^CC`) over uncertain member profiles. Solver: Gurobi (academic licence) via gurobipy.

Deliverables: (1) a LaTeX report written in **Overleaf** (not in this repo), (2) this code repo,
whose README must reproduce **every number and figure** of the report with **one command per
experiment**.

## 2. Where to read before you act

| File | What it is | When to read |
|---|---|---|
| [docs/ASSIGNMENT.md](docs/ASSIGNMENT.md) | Condensed brief: what each question must deliver, grading points, rules | Always, for the question you work on |
| [docs/PLAN.md](docs/PLAN.md) | Status board and task list per question | Always, first |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Modelling choices and their justification (graded!) | Before changing any formulation |
| [docs/RESULTS.md](docs/RESULTS.md) | Registry: every number/figure in the report ↔ command that produces it | Before and after running experiments |
| [docs/LOG.md](docs/LOG.md) | Append-only session log (also records closed review findings) | Skim the last entries at session start |
| [docs/REVIEW.md](docs/REVIEW.md) | **Open** review findings only (rules in §5) | Before fixing review findings, and after a review |
| [CODE_IMPROVEMENTS.md](CODE_IMPROVEMENTS.md) | Code-quality review: improvement steps for later | Before refactoring, and before writing new modules |
| [docs/NOTATION.md](docs/NOTATION.md) | Symbols used in the report ↔ names in the code | When writing LaTeX or naming variables |
| `assignment2_46750.pdf` | Full official assignment text | When ASSIGNMENT.md is not detailed enough |
| `README_initial.md` | Starter-package README (data formats, loader API, scenario generator) | When touching data loading or scenarios |

## 3. Repository map

```
main.py                    CLI entry point: python main.py --question <name> [--day d1] [--community base]
src/data_loader.py         Starter code (given): load_community() -> CommunityData (members = InputData, contract)
src/scenario_generation.py Starter code (given): Q3 scenario draws; use as is, report every seed
src/models/member.py       MemberModel: one member's appliance constraints added to a shared gurobipy model
src/models/config.py       DispatchConfig (metering/contract/tariffs_on/cap + beta/alpha/cap_scale) and CONFIGS (R, I, C, C_R_limit)
src/models/dispatch.py     CommunityDispatch: ONE LP for all Q1 configurations -> DispatchResult (members/hourly/summary, save())
src/validation.py          Q1 validation checks V1-V11 (python main.py --question validate_q1); extend for Q2/Q3
src/results.py             print_result(DispatchResult)
src/plotting.py            Figures per model (--visuals); MODEL_COLORS fixed for the whole report
src/compare.py             Q1 comparison R vs I vs C: settlement, IR, by type, rent (question1_compare)
src/experiments.py         Contract sensitivity sweeps: SweepSpec, SWEEPS, run_sweep(models=...), break-evens
src/model.py               LEGACY Assignment 1 single-consumer models. Do not build A2 work on it.
data/                      Given input data. NEVER edit these files; build variations in code.
results/<community>/<day>/ Generated outputs (git-ignored). Figures for the report go here.
```

## 4. Hard rules

1. **Never edit `data/*.json`.** Every variation (member mix, contract terms, day, uncertainty) is
   built in code from the loaded objects, as required by the assignment (Table 11).
2. **One parametrized model, not copies.** R/I/C share `MemberModel`; DP and SDP reuse the same
   members, contract and interface. Add switches/arguments, not duplicated functions.
3. **Every reported number must be reproducible** by one `python main.py ...` command. When you
   add an experiment, register it in `main.py` (`QUESTIONS_IMPLEMENTED` / `run_model`), add a row
   to `docs/RESULTS.md`, and add the command to `README.md`.
4. **Name model variants with superscripts** as in the report (`R`, `I`, `C`, `DP`, `DP^BB`,
   `DP^BB,IR`, `SDP^E`, `SDP^CVaR`, `SDP^CC`, …). Use the same names in code, figure legends,
   and the report. Register new names in `docs/NOTATION.md`.
5. **Validate before you analyse.** The required checks are in `docs/ASSIGNMENT.md` §Validation.
   A result that fails validation does not go in the report.
6. **Modelling choices are graded.** Any new or changed choice goes in `docs/DECISIONS.md`
   with a one-line motivation, *before* the result is reported.
7. **Constraints you need duals for** must be explicit constraints (`addLConstr`), not variable
   bounds. Read duals with `.Pi`. Sign convention: models are written as **maximization of surplus**.
8. **Units:** Δt = 1 h, so kWh/h and kW are numerically equal. Costs are in DKK, prices in DKK/kWh.
9. **Seeds:** every random draw (Q3) uses an explicit seed, which is recorded in `docs/RESULTS.md`.
10. **Do not commit or push** unless the user asks. Do not commit generated `results/`.
11. **Figures:** put them in `src/plotting.py` and reuse `MODEL_COLORS` (R blue, I orange, C aqua; add new models
    in the next categorical slot), `_style()` and `_member_order()`. The title states the finding; axes carry units;
    never use dual y-axes. Scripts must not block: `plt.show()` only in an interactive terminal (see `main.py`).
12. **No report drafts in the repository.** Never create report text files here: no `report/` folder, no `.tex`
    files, no draft `.md` sections. Report text goes in your chat reply only (see §6).
13. **Code style for new or changed code.** Imports go at the top of the module, never inside functions or
    branches. Shared constants (Δt, tolerances) come from one place, not new literals. Keep functions short and
    single-purpose (split anything much over ~50 lines), give `community` and other parameters type hints, avoid
    one-letter names like `I`/`l`, raise exceptions instead of `assert` for runtime checks, and keep console output
    ASCII (the Windows console cannot print `≈`, `∈`). Existing violations and the planned clean-up are listed in
    `CODE_IMPROVEMENTS.md`. Do not refactor beyond your task unless the user asks.

## 5. Workflow: plan → execute → document

**At session start**
- Read `docs/PLAN.md` and the last 2–3 entries of `docs/LOG.md`.
- Restate the task in one or two sentences and name the PLAN item it belongs to (add one if missing).

**Plan** (for anything beyond a trivial fix)
- Write the plan as sub-bullets under the PLAN item: the files to touch, the formulation change,
  the validation you will run, and the **hypothesis** for any experiment (expected effect, metric,
  cause). The assignment requires hypotheses to be stated before results are observed.

**Execute**
- Make small, focused changes. Run the affected `python main.py --question ...` commands.
- Run the relevant validation checks. If a check fails, stop and report; do not tune around it.

**Document** (before you end the session; this is part of the task)
- `docs/PLAN.md`: tick or update the item's status.
- `docs/LOG.md`: append one entry using the template in that file.
- `docs/RESULTS.md`: update any number that changed. Mark report numbers that are now stale.
- `docs/DECISIONS.md`: add or modify modelling choices.
- `README.md`: add the commands for new experiments.
- If the report text must change, say so explicitly in the LOG entry ("Report: update §1.3 —
  manager surplus is now X"). Agents cannot see Overleaf, so the human applies the change.

**Reviews** (`docs/REVIEW.md` holds **open findings only**)
- A reviewer adds each new finding as one short item: ID, severity, title, the evidence, and what would close it.
  Take the next free ID shown at the top of the file and update it there; IDs are never reused.
- Whoever fixes a finding sets it to `[~]` and adds one line on what changed. Do not delete it yourself.
- The reviewer verifies `[~]` items. A verified item is **deleted** from REVIEW.md, and one line goes into
  `docs/LOG.md` ("Closed R-Q1-0xx: …"). History lives in git and LOG.md, so REVIEW.md never keeps closed items,
  dated review entries or long evidence logs.
- `[!]` marks a blocked item or an accepted risk; say who must decide.

## 6. Working on the report (Overleaf)

- The report lives in Overleaf, outside this repo. If the user pastes LaTeX or a PDF into the chat, treat that
  as the current version.
- **Never write report drafts into the codebase** (hard rule 12). When the user asks for report text, give
  LaTeX ready to paste **in the chat reply**, using the notation in `docs/NOTATION.md`.
- Report style required by the assignment: concise; one argument per question; only what changes
  from the previous question is restated; every new symbol goes in the nomenclature; every figure
  answers "what happens to Y when X changes, and why"; numbers always against a reference.
- Never invent numbers. Every number in report text must come from a run listed in `docs/RESULTS.md`.

## 7. Environment

- Windows 11; Python 3.11+; `pip install -r requirements.txt` or `conda env create -f environment.yaml`.
- A Gurobi **academic licence** is needed for every question: even the Q1 models exceed the size limit of the
  restricted licence that ships with gurobipy.
- Smoke test: `python main.py` (prints the base case), then `python main.py --question question1_base`.
