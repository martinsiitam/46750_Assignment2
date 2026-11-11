# LOG — append-only session log

Newest entry at the **bottom**. One entry per working session (human or agent). Do not rewrite
old entries; correct them in a new one.

Template:

```
## YYYY-MM-DD — <agent or person> — <short title>
- Task / PLAN item:
- Changed: <files + one line each>
- Ran: <commands> → <key numbers, or "matches RESULTS.md">
- Validation: <checks run and outcome>
- Report impact: <sections that need updating in Overleaf, or "none">
- Open issues / next step:
```

---

## 2026-11-04 — Claude (Claude Code) — agent workflow setup
- Task / PLAN item: set up shared agent instructions for planning, executing and documenting the work.
- Changed: `AGENTS.md` (canonical rules), `CLAUDE.md` (imports AGENTS.md), `docs/{ASSIGNMENT,PLAN,DECISIONS,RESULTS,LOG,NOTATION}.md`;
  `src/results.py`: fixed `show_reference_results`, which shadowed the `member_results` function (UnboundLocalError).
- Ran: all three Q1 commands → every Q1 number in the report reproduced (see RESULTS.md).
- Validation: none of the formal checks yet (the R-limit case of C is still open).
- Report impact: none from the numbers. PLAN.md lists missing Q1 items (sensitivity study, by-type settlement analysis, figures) and nomenclature cleanup.
- Open issues / next step: `.gitignore` excludes `data/` (blocks the Q3 scenario deliverable); README needs one command per experiment.

## 2026-11-04 — Claude (Claude Code) — Q1 foundation: one parametrized model + validation
- Task / PLAN item: Q1 "refactor into one parametrized model" + "validation R-limit" (plan approved in plan mode).
- Changed: new `src/models/config.py` (DispatchConfig, CONFIGS), `src/validation.py` (V1–V7);
  `src/models/dispatch.py` rewritten as `CommunityDispatch` → `DispatchResult` (old solve_* kept as wrappers);
  `src/results.py` → `print_result`; `main.py` (validate_q1, saves CSVs to results/<community>/<day>/, dead code removed); README.
- Ran: question1_base / _individual / _community → totals identical to the pre-refactor baseline; member totals within 0.005 DKK (print rounding).
  `validate_q1` → all PASS. New facts: C is at the cap in 18/24 h (matches the assignment); κ from our R = file shares.
- Validation: V1–V7 PASS (see DECISIONS D08–D10).
- Report impact: no numbers change. Optional: mention the validation (C^R-limit reproduces R exactly) in §1 or the appendix.
  The per-member split of C's local cost vs payment can differ by a few øre between runs (degenerate LP, D10); totals are invariant.
- Open issues / next step: Q1 sensitivity study using `replace(CONFIGS[...], beta=..., cap_scale=...)`; figures.

## 2026-11-04 — Codex — review of Q1 foundation and validation
- Task / PLAN item: review the completed Q1 parametrized-dispatch and validation foundation before the contract sensitivity study.
- Changed: added `docs/REVIEW.md` with four prioritized findings and recommended corrections; no model code or results changed.
- Ran: `python -m compileall -q main.py src` and static/generated-output checks; saved R/I/C totals match `docs/RESULTS.md`.
- Validation: static checks passed; solver runs were unavailable because Gurobi is licensed to user `marti`, not `codexsandboxoffline`.
- Report impact: none; the findings do not invalidate the saved base-case numbers.
- Open issues / next step: resolve the three medium-priority findings in `docs/REVIEW.md`, strengthen V2, then rerun `validate_q1` before the Q1 sensitivity study.

## 2026-11-04 — Claude (Claude Code) — `--visuals` figures for the Q1 models
- Task / PLAN item: Q1 figures (per model). The user chose four plots; no comparison figures yet; save + show.
- Changed: new `src/plotting.py` (imports_vs_cap, prices, costs, load_shift; MODEL_COLORS R/I/C fixed);
  `main.py` (`--visuals`, `--no-show`; windows only in an interactive terminal; R solved as the grey reference for I and C);
  `dispatch.py` (members gain `discomfort_cost` and `pv_cost`, summary gains discounted `tau_imp`/`tau_exp`; no existing columns changed).
- Ran: all three `question1_* --visuals --no-show` → 12 figures × PDF/PNG in results/base/d1/figures; validate_q1 → ALL PASS.
- Validation: visual inspection of the PNGs. Titles match the known numbers (R: 9 h, 66.7 kWh above the cap, peak 27.60 kW;
  C: at the cap in 18 h; λ above the import price in the same 18 h; I and C: 13/16 members pay more than under R).
- Report impact: figures are ready to upload to Overleaf (PDF). Suggested picks: q1_C_imports_vs_cap (C meets the cap, vs R),
  q1_C_prices (the cap rent in λ), q1_C_costs (IR vs R); load_shift heatmaps for the flexibility discussion.
- Open issues / next step: docs/REVIEW.md findings (Codex); R/I/C comparison figures with the sensitivity study.

## 2026-11-04 — Claude (Claude Code) — fix exceedance shading in imports_vs_cap
- Task / PLAN item: Q1 figures. The user spotted hour 15 only half-shaded in the R import plot.
- Changed: `src/plotting.py::plot_imports_vs_cap` draws the exceedance as one full-width bar per hour instead of
  `fill_between(where=..., step="mid")`, which dropped half an hour at the ends of a run and hid isolated hours (R: hours 4, 8, 9).
- Ran: question1_base / _individual `--visuals --no-show` → all 9 R hours and 3 I hours are now shaded. No numbers changed.
- Report impact: re-export q1_R_imports_vs_cap / q1_I_imports_vs_cap if already uploaded to Overleaf.

## 2026-11-04 — Claude (Claude Code) — resolve the Codex review (docs/REVIEW.md)
- Task / PLAN item: "Resolve the Codex review findings" (all four; plan approved).
- Changed: `src/validation.py` (V7 bound p + max(τ̃, α); V2-balance / V2-netting / V2-R-cost; new V8 for parameter guards);
  `src/models/config.py` (β ∈ [0, 1], α ≥ 0, finite cap_scale > 0); `src/models/dispatch.py` (`hours_cap_binding` →
  `hours_at_or_above_community_cap` + `hours_shared_cap_binding` + individual-cap binding metrics);
  `src/results.py`, `src/plotting.py` (use the new metrics); REVIEW/DECISIONS (D04, D09)/RESULTS/README/PLAN.
- Ran: validate_q1 → V1–V8 ALL PASS; question1_base/_individual/_community → totals unchanged (398.24 / 480.13 / 372.16).
- Validation: V2-R-cost max member diff 1e-14, so the limit-case schedules are R-optimal member by member.
- Report impact: no numbers change. New for §1.2: under I the individual caps bind in 276 of 384 member-hours
  (21 of 24 h with ≥1 member at its cap), which explains I's cost. For §1.3: the shared cap binds in 18 h.
- Open issues / next step: Q1 sensitivity study.

## 2026-11-04 — Codex — Q1 re-review and review-log conversion
- Task / PLAN item: re-review the Q1 foundation/validation and convert `docs/REVIEW.md` into a checkable time log.
- Changed: `docs/REVIEW.md` now has a stable finding tracker plus append-only dated entries; marked R-Q1-001–004
  resolved and added R-Q1-005–007. Added the new open review gate to `docs/PLAN.md`.
- Ran: `python -m compileall -q main.py src` (PASS); inspected three generated Q1 figures; attempted
  `python main.py --question validate_q1`.
- Validation: the original fixes are present, and the normal-user LOG records V1–V8 passing. The fresh Codex solver
  run remains blocked by the Gurobi username mismatch (`marti` vs `codexsandboxoffline`).
- Report impact: regenerate the I/C price figures after correcting their excess-import price annotation; no numerical
  report value is stale.
- Open issues / next step: close R-Q1-005–007 in `docs/REVIEW.md`, rerun `validate_q1`, then start the Q1 contract sweep.

## 2026-11-04 — Claude (Claude Code) — close review findings R-Q1-005 … R-Q1-007
- Task / PLAN item: "Resolve the Q1 re-review findings R-Q1-005–007" (plan approved).
- Changed: `src/plotting.py` (excess price annotation `p_t + α`; `CAP_TOL_KW` for shading/at-cap + assert vs the summary;
  shorter R/I price title; τ vs τ̃ legend by contract); `src/models/dispatch.py` (`CAP_TOL_KW`, commented tolerances);
  `main.py`, `src/validation.py`, `AGENTS.md` (V1–V8); `docs/REVIEW.md` (tracker ticked + dated entry), `docs/PLAN.md`.
- Ran: validate_q1 → V1–V8 ALL PASS; all three `question1_* --visuals --no-show` → totals 398.24 / 480.13 / 372.16 unchanged.
- Validation: shaded exceedance hours = `hours_above_cap` (R 9, I 3, C 0), enforced by the new assert.
- Report impact: re-upload q1_{R,I,C}_prices if already in Overleaf; no numbers change.
- Open issues / next step: Q1 contract sensitivity study.

## 2026-11-04 — Claude (Claude Code) — README rewritten for graders
- Task / PLAN item: README (repo hygiene), so teachers can rerun every experiment easily.
- Changed: `README.md`. Quick start (env, Gurobi licence, five commands), experiments mapped to report sections,
  expected key numbers per model, figures, validation V1–V8, options, output tables, data, code map, reproducibility notes.
- Ran: `python main.py`, `--demo`, `validate_q1` (d1 and d2), `question1_community --day d2`: all commands in the README work.
- Notes: the README now says the academic Gurobi licence is needed **already for Q1** (R has 2504 variables, C 2216
  constraints, above the 2000 restricted limit). Q2/Q3 sections are placeholders until implemented.
- Report impact: none.
- Open issues / next step: fill the Q2/Q3 sections (commands, seeds, scenario files) as they are implemented.

## 2026-11-04 — Codex — thorough audit against official assignment and grading
- Task / PLAN item: assignment/grading audit of current work, including the previously supplied report snapshot.
- Changed: appended a detailed audit to `docs/REVIEW.md` with findings R-Q1-008–016, evidence, criterion exposure and
  acceptance checks; retained the prior review history and closed statuses. Updated `docs/PLAN.md` and added a
  day-specific validation caveat in `docs/RESULTS.md`. Read-only diagnostic script is under git-ignored
  `results/review_2026-11-04/`; no model or data files were changed.
- Ran: compileall, default CLI, scenario demo, base/d1 `validate_q1` (V1–V8 PASS), day checks d2–d4 (PASS), and d5
  (V5 FAIL; stopped the day sweep). Ran diagnostic optimal-face LPs for d5, base C with three LP methods, saved
  appliance/accounting checks, data-tracking checks, PDF inspection and selected figure inspection.
- Validation: solver checks were successfully run outside the sandbox with approval under the academic licence.
  The d5 failure is a false uniqueness assumption in V5: its supplied shares are compatible with an R optimum,
  while gross imports can vary over the optimal face. No tolerance was changed and no failure was tuned away.
- Report impact: current d1 numbers remain valid. Add the mandatory contract sensitivity, full type-based IR analysis
  vs R/I and rent explanation; repair the nomenclature and complete the number registry. These report findings refer
  to the supplied 12-page PDF, not live Overleaf. Q2/Q3 remain planned work.
- Open issues / next step: address R-Q1-010 before using d5 as validated evidence; complete the required Q1 analyses
  (R-Q1-008/009) and the remaining audit findings. This audit did not certify d6/d7.
## 2026-11-04 — Codex — legacy model constraint TODO cleanup
- Task / PLAN item: Repo hygiene — complete the legacy `FlexibleConsumerModel` constraint block in `src/model.py`.
- Changed: removed the stale constraint TODO; the existing formulation already explicitly enforces hourly balance, load and PV bounds, and nonnegative imports/exports.
- Ran: `python -m py_compile src/model.py` plus a focused source assertion for the seven constraint families.
- Validation: focused Python compile and structural source checks; no experiment or reported result changed.
- Report impact: none.
- Open issues / next step: none for this cleanup.

## 2026-11-04 — Claude (Claude Code) — audit findings, Phases A–C (R-Q1-008/009/010/012/013/014/015)
- Task / PLAN item: plan approved; Phases A–C only (D: R-Q1-011 and E: R-Q1-016 left open).
- Changed: `src/models/config.py` (`check_contract_terms`, `tie_break`), `src/models/dispatch.py` (resolved-term checks,
  least-exceedance second stage for R, summary gains energy/tariff/penalty cost, load deviation, congestion rent),
  `src/validation.py` (V5 face LP + ranges, V8 two routes, V9, V10), new `src/compare.py`, `src/experiments.py` (sweeps),
  `src/results.py` (`print_sweep`), `src/plotting.py` (compare + sweep figures), `main.py` (4 new commands), README,
  PLAN (hypotheses written before the runs, then outcomes), DECISIONS D05/D10–D13, RESULTS, NOTATION, AGENTS, REVIEW,
  `report/drafts/q1_{settlement,sensitivity}.tex`.
- Ran: validate_q1 on d1–d7 → V1–V10 ALL PASS; Q1 models; question1_compare; the three sweeps (coarse, then refined).
- Validation: the built-in sweep checks held at every point; the base point of each sweep reproduces V1.
- Report impact: **R's energy above the cap 66.70 → 66.30 kWh (Table 5, §1.1.3 STALE)**; paste the two drafts and new figures.
- Key findings: C pays for β ≥ 0.48 and f ≥ 1.14; I only for f ≥ 1.85 or α ≤ 1.50; the cap is hard for α ≥ 4.5
  (theory 4.31); a loose cap (f ≥ 4) gives C a higher peak than R; asset class (PV), not slope, decides who gains under
  C's settlement; budget = congestion rent.
- Open issues / next step: Codex re-review of the `[~]` items; Phase D (R-Q1-011) and E (R-Q1-016); then Q2.

## 2026-11-04 — Claude (Claude Code) — README made concise
- Task: user asked for a shorter README with no results in it.
- Changed: `README.md` rewritten (225 → ~85 lines). It keeps setup, licence, the command per report section, options, the
  output layout, a one-line description of each validation check, the code map and reproducibility rules. Removed the
  expected numbers, break-evens and explanatory prose. Results live in `docs/RESULTS.md` only.
- Report impact: none.

## 2026-11-04 — Codex — mistakes in the recent Q1 sweep implementation
- Task / PLAN item: review the recent sweep implementation; report only confirmed mistakes.
- Changed: added findings R-Q1-017–022 and a dated entry to `docs/REVIEW.md`; completed the review item in PLAN.
  Diagnostic script is under ignored `results/review_2026-11-04/review_sweep.py`; no implementation/data fixes.
- Ran: the three `run_sweep` specs in memory, compileall, selected off-grid cap solves, a hard-cap feasibility/cost
  diagnostic at f=0.88, beta=1 optimal-face gross-import minimization, and C with the accepted min-exceedance
  tie-break. Existing CSVs and figures were inspected and not overwritten.
- Validation: all three default sweeps completed their built-in checks. The diagnostics demonstrate errors that
  those checks miss, especially artificial full-discount flows and invalid settlement duals for the shared-meter
  tie-break configuration.
- Report impact: correct the draft's f<0.9 physical-infeasibility explanation, linear discount-cost claim and f=2.5
  universal compliance boundary. D11's cap-slack claim is contradicted by its own sweep. Correct the affected
  registry/decision wording and regenerate beta=1 outputs after choosing physical flows.
- Open issues / next step: resolve R-Q1-017–022; the review did not apply model fixes.

## 2026-11-04 — Codex — refresh notation registry
- Task / PLAN item: update `docs/NOTATION.md` to match the current implementation.
- Changed: expanded NOTATION with precise contract and battery mappings, time/energy conventions, primary economic
  duals, settlement/IR definitions, DSO metrics and sweep threshold semantics; distinguished planned Q2/Q3 notation.
  Marked the notation task complete in PLAN. No formulation, numerical results or review statuses changed.
- Ran: source inspection; Python checks of Markdown table widths and 14 updated code references; documentation diff check.
- Validation: 78 table rows and all 14 selected references passed; no solver run needed for this documentation change.
- Report impact: update the Overleaf nomenclature and use the documented SoC indexing, cost/settlement distinction,
  cap-dual units and reference-specific metrics. The live report was not edited; R-Q1-016 remains open.
- Open issues / next step: apply the nomenclature cleanup in Overleaf; this update does not re-review the sweep fixes.

## 2026-11-04 — Claude (Claude Code) — fixes for Codex sweep review R-Q1-017 … 022
- Task: implement the fixes from the latest Codex review entry ("mistakes in the recent sweep implementation").
- Changed: dispatch (first-stage duals cached; `min_gross_exchange` second stage; `simultaneous_exchange_kWh`,
  `penalised_excess_kWh`; budget = rent check), config (`TIE_BREAKS`), experiments (flow selection, `min_possible_excess`,
  bisected thresholds with brackets, cap grid to 7, new built-in checks), validation (V10 tie-break variants),
  results/plotting (new threshold format, staggered labels), draft §1.5, DECISIONS D11/D12/D14, PLAN, RESULTS, README, REVIEW.
- Ran: validate_q1 d1–d7 → ALL PASS; Q1 models and compare unchanged; three sweeps regenerated; figures inspected.
- Report impact: revised §1.5 draft (H-β now partly confirmed; new thresholds 0.484 / 1.139 / 1.847 / 0.875–0.880 / 2.477 /
  5.854 / 4.310 / 1.496); re-export the sweep figures.
- Open: R-Q1-011, R-Q1-016; Codex re-review of the `[~]` items.

## 2026-11-04 — Claude (Claude Code) — no report drafts in the codebase
- Task: user decision: report drafts are no longer created in the repository.
- Changed: `AGENTS.md`: new hard rule 12, and §6 now says to give report text in the chat reply only. Deleted the
  untracked `report/` folder (`report/drafts/q1_sensitivity.tex`). `docs/PLAN.md` and `docs/RESULTS.md` no longer point
  to drafts; the RESULTS "Report" column says "not yet" for numbers not yet in Overleaf.
- History: earlier REVIEW/LOG entries that mention the drafts are kept unchanged (historical record).
- Report impact: §1.3.3 (settlement) and §1.5 (sensitivity) are to be written by the group in Overleaf.

## 2026-11-04 — Codex — Q1 re-review and evaluation-matrix grade
- Task / PLAN item: re-review Q1, update PLAN/REVIEW and assess the work against the official Q1 evaluation matrix.
- Changed: REVIEW records eight newly verified closures (010/012/015/017/018/019/020/022), the remaining 021
  threshold-label issue, new 023 on slope-and-asset interpretation, and a provisional 22/29 assessment with evidence.
  PLAN now reflects verified validation/figures, approximate threshold brackets, report gates and completion priorities.
- Ran: `validate_q1` on d1–d7; all seven Q1 experiments with `--visuals --no-show` through the CLI entry function,
  redirecting only the output root to ignored `results/review_2026-11-04/q1_regrade/outputs/`; compileall; independent
  CSV arithmetic and appliance checks; direct solves at f=0.875, f=0.88, beta=0.48 and alpha=4.310.
- Validation: all applicable V1–V10 checks and experiment runs passed. Sweep tables (63/102/57 rows) match saved
  numerical outputs exactly excluding runtime. Original generated results were preserved. No numerical registry
  value or model formulation changed. Documentation consistency/diff checks passed.
- Report impact: correct approximate-boundary language (beta=0.48 still loses to R; f=0.88 still violates the cap),
  explain both slope and assets against R/I, integrate the sensitivity/settlement arguments and figures, update
  R exceedance to 66.30, and replace the A1 nomenclature. Assessment uses the supplied snapshot; live Overleaf unseen.
- Concurrent change respected: Claude recorded the user's no-repository-drafts preference and removed the report
  draft during this review. No draft was recreated; its absence is not a defect or a grading deduction.
- Open issues / next step: 008/009/014/016 require report completion/verification; 013 uniqueness wording and
  021 threshold labels remain; 023 needs the corrected report interpretation. Address 011 before optional mix studies.

## 2026-11-04 — Claude (Claude Code) — Q1 re-review fixes (021 follow-up, 023, 013, 011)
- Task: plan approved for the open items of the Codex Q1 re-review.
- Changed: break-even endpoints and approximate labels (experiments, plotting, results); slope × asset matrix,
  benefit decomposition and heatmap (compare, plotting); D13/README uniqueness wording; mix guard in
  `CommunityDispatch.build()` and V11 (validation); RESULTS, D11, PLAN, README, REVIEW.
- Ran: validate_q1 d1–d7 → V1–V11 ALL PASS; question1_compare and the three sweeps regenerated; Q1 totals unchanged.
- Report impact: §1.5 thresholds must be written as approximate (β* ≈ 0.484 etc.; f = 0.88 still exceeds). §1.3.3 must
  explain who gains by slope × asset against both R and I. Wording and a nomenclature table were given in chat.
- Open: R-Q1-016 (until in the report); report integration of 008/009/014; recommendations for each decision-maker.

## 2026-11-04 — Claude (Claude Code) — docs cleanup and code-quality review
- Task: user asked to clean up the .md files, keep only open findings in REVIEW.md, and review code quality.
- Changed:
  - `docs/REVIEW.md` rewritten: open findings only (008, 009, 011, 013, 014, 016, 021, 023), with the rules and
    next free ID R-Q1-024. Closed R-Q1-001–007, 010, 012, 015, 017, 018, 019, 020, 022 (all verified by Codex) were
    removed together with the dated review entries; their history is in git and earlier LOG entries.
  - `AGENTS.md`: "Reviews" rules in §5 (open-only REVIEW.md; the reviewer deletes verified items and logs one line); REVIEW.md
    and CODE_IMPROVEMENTS.md added to §2; hard rule 13 (code style for new code: imports at the top, shared constants,
    short functions, type hints, no `assert` for runtime checks, ASCII console output); licence note corrected.
  - `docs/PLAN.md` condensed (finished audits removed, open work kept, code-quality item added).
  - `docs/RESULTS.md`: stale d5 audit note replaced by the D13 one-liner.
  - New `CODE_IMPROVEMENTS.md`: 18 prioritised improvement steps (CI-01 … CI-18) with locations, effort, risk and
    a safe procedure (snapshot and diff all outputs). No code was changed.
- Report impact: none.

## 2026-11-08 — Codex — Overleaf revision handoff
- Task / PLAN item: prepare section-specific revision steps from the supplied `Assignment_2_state08112026.pdf`.
- Changed: marked the handoff task complete in PLAN; implementation of the report changes remains pending in Overleaf.
- Ran: read the complete 12-page snapshot; cross-checked RESULTS, DECISIONS, NOTATION, open findings, comparison
  matrix/decomposition and cap-threshold CSV; confirmed the recommended PDF figures exist. No solver runs this session.
- Validation: the supplied snapshot still has the old nomenclature, 66.70 kWh for R and no sensitivity section.
  Current registered costs and settlement totals agree with the existing base-case discussion; the main additions
  are selection rules, full by-type settlement interpretation and the contract study with approximate thresholds.
- Report impact: retain the core R/I/C formulations, clarify prescribed shares and solution selection; replace
  nomenclature, correct section 1.1.3/Table 5, expand section 1.3.3, add section 1.5, validation evidence and a
  decision-maker conclusion. Review AI disclosure and front-matter date. Concrete steps were supplied in chat only.
- Open issues / next step: the group applies the edits in Overleaf and exports an updated snapshot for verification.
  No report draft files were created, no review finding was closed, and no numerical result changed.

## 2026-11-08 — Claude (Claude Code) — Q1 report rewrite (text in chat only)
- Task: user supplied the 2026-11-08 report snapshot (unchanged since 2026-11-01) and asked to rewrite the report.
- Changed: `docs/RESULTS.md` gained six rows for numbers newly quoted in the text (R hours above the cap and max exceedance;
  λ range and max μ; individual cap sizes; discomfort by slope class; DSO revenue; model sizes). No code changed,
  and no report file was written to the repo (AGENTS rule 12).
- Report impact: full Q1 LaTeX supplied in chat (nomenclature, §1.1–1.6, appendix). It fixes R's exceedance (66.30),
  adds the settlement (slope × asset, both benchmarks), the sensitivity study (approximate thresholds) and the
  recommendations. Closes the text side of R-Q1-008/009/016/021/023 once pasted; verify on the next snapshot.

## 2026-11-08 — Codex — individual-contract subsection check
- Task / PLAN item: review the user's pasted individual-contract subsection; supply necessary corrections in chat.
- Changed: PLAN records the text check. No code, results, report files or review statuses changed.
- Ran: inspected D04/D05, dispatch binding-count logic, saved I summary/member-hour data and the base cap-sweep row.
- Validation: equations and rounded cost results match the implementation. The 276 count measures fully used
  below-cap allowances, including hours with excess imports; it is not the count of imports exactly at the cap.
  The minimum-excess diagnostic supports 4.29 kWh unavoidable individual excess at the base terms.
- Report impact: clarify prescribed shares compatible with an R optimum; describe the binding count correctly;
  attribute unavoidable excess to the physical feasibility calculation and identify the individual-cap metric.
- Open issues / next step: apply the corrections in Overleaf; verify the integrated section on the next snapshot.

## 2026-11-08 — Codex — community-contract subsection check
- Task / PLAN item: review the user's pasted community-contract subsection.
- Changed: PLAN records completion of the text check; corrections supplied in chat only.
- Ran: inspected saved C hourly prices/cap duals and member comparison, with D06/D10 and the prior verified formulation.
- Validation: formulation, aggregate costs, binding hours and IR counts agree. Manager surplus is congestion rent,
  not an unqualified total value of the cap. The cap premium applies in hours with positive cap dual; net suppliers
  receive the internal price. Non-PV members lose against R, but C4 gains about 0.08 DKK against I; C2_PV loses
  about 0.52 DKK against R, so gains cannot be attributed to PV ownership alone.
- Report impact: qualify aggregate member savings, define the rent identity and retain both outside benchmarks
  when explaining the slope/asset interaction. No model, results or review statuses changed; no solver run required.
- Open issues / next step: apply the corrected explanation in Overleaf and verify it in an integrated snapshot.

## 2026-11-11 — Codex — Q2 conceptual explanation
- Task / PLAN item: explain the Q2 dynamic-pricing deliverables and a general bilevel/MILP approach in chat.
- Changed: no model, code, results or report text; Q2 implementation and modelling decisions remain open.
- Ran: reviewed the Q2 brief, plan, notation and decisions against the official assignment PDF.
- Validation: conceptual explanation only; no experiments or solver runs.
- Report impact: none; the explanation does not establish new results.
- Open issues / next step: choose and document Q2 modelling decisions before implementation and validation.

## 2026-11-11 — Codex — Q2 mathematical documentation
- Task / PLAN item: document the three Q2 pricing variants in `MATH.md` for the user's review.
- Changed: added proposed member and manager equations, soft-cap accounting, budget and IR constraints,
  a KKT/SOS1 or big-M reformulation and strong-duality payment identity, plus validation considerations.
  PLAN records the documentation task as complete; the Q2 implementation items remain open.
- Ran: checked the equations and conventions against `MemberModel`, the Q1 dispatch decisions and the Q2 brief.
- Validation: analytical documentation check only; no model implementation, solver run or experiment.
- Report impact: none; this is working model documentation, not report text or a numerical result.
- Open issues / next step: select price bounds, outside option, complementarity method and infeasibility policy;
  validate the eventual implementation against C and the KKT and accounting residuals.
