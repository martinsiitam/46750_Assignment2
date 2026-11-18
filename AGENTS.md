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
| [docs/PLAN.md](docs/PLAN.md) | Open work only: tasks still to do or in progress, per question | Always, first |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Modelling choices and their justification (graded!) | Before changing any formulation |
| [docs/RESULTS.md](docs/RESULTS.md) | Registry: every number/figure in the report ↔ command that produces it | Before and after running experiments |
| [docs/REVIEW.md](docs/REVIEW.md) | **Open** review findings only (rules in §5) | Before fixing review findings, and after a review |
| [docs/NOTATION.md](docs/NOTATION.md) | Symbols used in the report ↔ names in the code | When writing LaTeX or naming variables |
| [docs/Question1.md](docs/Question1.md), [docs/Question2.md](docs/Question2.md) | Model documentation per question: formulation with plain-language explanations of each concept, metrics, results placeholder | Before changing a model; update it with every formulation change, and keep the plain-language style |
| `assignment2_46750.pdf` | Full official assignment text | When ASSIGNMENT.md is not detailed enough |
| `README_initial.md` | Starter-package README (data formats, loader API, scenario generator) | When touching data loading or scenarios |

## 3. Repository map

```
main.py                    CLI entry point: python main.py --question <name> [--day d1] [--community base]
src/data_loader.py         Starter code (given): load_community() -> CommunityData (members = InputData, contract)
src/scenario_generation.py Starter code (given): Q3 scenario draws; use as is, report every seed
src/models/member.py       MemberModel: one member's appliances (load, PV, battery) added to a shared gurobipy model
src/models/config.py       DispatchConfig (4 switches + contract terms), CONFIGS (R, I, C, C_R_limit), shared constants
src/models/dispatch.py     CommunityDispatch: one LP for every Q1 configuration -> DispatchResult (tables + save())
src/models/member_kkt.py   MemberKKT: a member's KKT conditions at posted prices (Q2), written out explicitly
src/models/pricing.py      Q2 dynamic pricing: DynamicPricing (C's model + prices + KKT), variants DP, DP^BB,
                           DP^BB,IR, DP^BB,IR-fee
src/compare.py             Q1 comparison R vs I vs C: Table 5, settlement, IR, slope x asset matrix, rent
src/experiments.py         Q1 contract sweeps on a grid: SweepSpec, SWEEPS, run_sweep, break-evens
src/q2_analysis.py         Q2 comparison of the pricing steps against R, I, C, and the same steps along the cap
src/validation.py          The validation checks the assignment requires (validate_q1, validate_q2)
src/results.py             Console tables
src/plotting.py            Figures (--visuals); MODEL_COLORS and MODEL_NAMES fixed for the whole report
src/README.md              Plain-language guide to every file in src/ (keep it up to date)
data/                      Given input data. NEVER edit these files; build variations in code.
results/<question>/<model>/<day>/   Generated outputs (git-ignored), e.g. results/Q1/C/d1/. Only the user writes here.
```

## 4. Hard rules

1. **Never edit `data/*.json`.** Every variation (member mix, contract terms, day, uncertainty) is
   built in code from the loaded objects, as required by the assignment (Table 11).
2. **One parametrized model, not copies.** R/I/C share `MemberModel`; DP and SDP reuse the same
   members, contract and interface. Add switches/arguments, not duplicated functions.
3. **Every reported number must be reproducible** by one `python main.py ...` command. When you
   add an experiment, register it in `main.py` (`QUESTIONS`), add a row to `docs/RESULTS.md`, and add the
   command to `README.md`.
4. **Name model variants with superscripts** as in the report (`R`, `I`, `C`, `DP`, `DP^BB`,
   `DP^BB,IR`, `SDP^E`, `SDP^CVaR`, `SDP^CC`, …). Use the same names in code, CSV files and the report's
   formulas. Figures are read by people, so their titles, legends and tables use the plain names in `MODEL_NAMES`
   (`src/plotting.py`), e.g. "No contract" for R. Register new names in `docs/NOTATION.md`, `MODEL_NAMES` and the
   table in `src/README.md`.
5. **Validate before you analyse.** The required checks are in `docs/ASSIGNMENT.md` §Validation, and
   `src/validation.py` implements exactly those. A result that fails validation does not go in the report.
6. **Modelling choices are graded.** Any new or changed choice goes in `docs/DECISIONS.md`
   with a one-line motivation, *before* the result is reported.
7. **Constraints you need duals for** must be explicit constraints (`addLConstr`), not variable
   bounds. Read duals with `.Pi`. Sign convention: models are written as **maximization of surplus**.
8. **Units:** Δt = 1 h, so kWh/h and kW are numerically equal. Costs are in DKK, prices in DKK/kWh.
9. **Seeds:** every random draw (Q3) uses an explicit seed, which is recorded in `docs/RESULTS.md`.
10. **Do not commit or push** unless the user asks. Do not commit generated `results/`.
11. **Figures:** as few as possible: only what an argument in the report needs; anything a small table can show
    goes in a table instead. Put them in `src/plotting.py` and reuse `MODEL_COLORS` (R blue, I orange, C aqua; add new
    models in the next categorical slot), `_style()`, `_new_figure()` and `_table()`. The title only names what is shown
    (e.g. "Community contract, central dispatch · import at the DSO meter"); never write a conclusion in the title or
    on the chart, because the finding belongs in the report caption. A small table of key numbers may sit above the
    plot; panels share the x-axis; axes carry units; never use dual y-axes. Save PNG into the model's own folder
    (`results/<question>/<model>/<day>/`).
    Scripts must not block: `plt.show()` only in an interactive terminal (see `main.py`).
12. **No report drafts in the repository.** Never create report text files here: no `report/` folder, no `.tex`
    files, no draft `.md` sections. Report text goes in your chat reply only (see §6). Exception, at the user's request
    (2026-11-16): the model documentation `docs/QuestionN.md` (formulation, description, results placeholder) is kept
    in the repository and must match the code.
13. **Simplicity first.** Build what the assignment asks for, and nothing more: no extra checks, switches,
    tie-breaks or diagnostics unless the assignment requires them or the user asks. Prefer the simplest code that
    a third-party reviewer can follow, and delete code that is no longer used.
14. **Readable code.** Comments are plain English sentences. Name things with the code's own variable names, and
    never use undefined symbols or math shorthand in comments (not "z >= l - l_ref"; instead "the deviation is at
    least the load above the reference load"). Every module starts with a short docstring that says what it does
    and defines its quantities.
15. **Code style.** Imports go at the top of the module, never inside functions or branches. Shared constants
    (time step, tolerances) come from `src/models/config.py`, not new literals. Keep functions short and
    single-purpose, give parameters type hints, avoid one-letter names like `I`/`l`, raise exceptions instead of
    `assert`, and keep console output ASCII (the Windows console cannot print `≈`, `∈`).
16. **Only the user runs the models and generates results.** Agents build the code and the mathematical model. They
    never run optimisations, experiments, sweeps or validations (`python main.py --question ...`), and never write
    into `results/`. When a result is needed, give the user the exact commands (with the expected run time) and wait
    for the reported output. Quick static checks that solve no model (imports, grep, reading files) are fine.
17. **Only what the graders need.** The repository holds the code, the given data, the READMEs and `docs/`. No
    review tools, logs, scratch scripts, diagnostics or installed packages go into the repository or `results/`;
    keep such files in a scratch folder outside the repository and delete them when done.
18. **Clear context when switching tasks.** When the user clearly switches to a different task, use `/clear`
    before starting the new task to reduce unrelated context and token usage. Follow-ups, corrections and remaining
    steps of the current task do not count as a task switch. Invoke `/clear` yourself only if the client provides an
    explicitly supported action for it; never run it as a shell command or claim to have cleared context without doing so.
    If the user must run it, your first response must notify them: "Please run `/clear`, then resend your new task:
    <brief task description>." End the turn and wait. Before that notification, do not call tools, read files, edit
    files, plan or begin work on the new task. Resume only after the context has been cleared and the task resent,
    unless the user explicitly instructs you to continue without clearing. This rule takes precedence over the
    session-start reads in §5.

## 5. Workflow: plan → execute → document

**At session start**
- Read `docs/PLAN.md` (and `git log` for what changed recently).
- Restate the task in one or two sentences and name the PLAN item it belongs to (add one if missing).

**Plan** (for anything beyond a trivial fix)
- Write the plan as sub-bullets under the PLAN item: the files to touch, the formulation change,
  the validation you will run, and the **hypothesis** for any experiment (expected effect, metric,
  cause). The assignment requires hypotheses to be stated before results are observed.

**Execute**
- Make small, focused changes. Check them statically (imports, grep), without solving any model (rule 16).
- List the affected `python main.py --question ...` commands and the validation commands for the user to run.
- When the user reports the output, check the validation results. If a check fails, stop and report; do not tune
  around it.

**Document** (before you end the session; this is part of the task)
- `docs/PLAN.md`: update the item's status, and delete it once it is done (git keeps the history). Move the
  hypothesis of an experiment that has run, with its outcome, to `docs/RESULTS.md` (§ Hypotheses and outcomes).
- `docs/RESULTS.md`: update any number that changed. Mark report numbers that are now stale.
- `docs/DECISIONS.md`: add or modify modelling choices.
- `README.md`: add the commands for new experiments.
- If the report text must change, say so explicitly in your reply ("Report: update §1.3 —
  manager surplus is now X") and mark the number STALE in `docs/RESULTS.md`. Agents cannot see Overleaf, so the
  human applies the change.

**Reviews** (`docs/REVIEW.md` holds **open findings only**)
- A reviewer reads the code and the results the user has generated; like every agent, it runs no model (rule 16).
- A reviewer adds each new finding as one short item: ID, severity, title, the evidence, and what would close it.
  Take the next free ID shown at the top of the file and update it there; IDs are never reused.
- Whoever fixes a finding sets it to `[~]` and adds one line on what changed. Do not delete it yourself.
- The reviewer verifies `[~]` items. A verified item is **deleted** from REVIEW.md. History lives in git, so
  REVIEW.md never keeps closed items, dated review entries or long evidence logs.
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
- Smoke test (run by the user): `python main.py` (prints the base case), then
  `python main.py --question question1_base`.
