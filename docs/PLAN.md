# PLAN — status board

Status legend: `[ ]` todo · `[~]` in progress · `[x]` done · `[!]` blocked / needs a human decision.
Agents: add sub-bullets with the plan (files, formulation, validation, hypothesis) under an item before starting it,
and update the status when done. Keep this file short: finished detail goes to LOG.md, open review findings to
REVIEW.md, code-quality work to CODE_IMPROVEMENTS.md.

_Last cleaned: 2026-11-04_

## Repo and code

- [~] `README.md`: setup and Q1 commands done; add the Q2/Q3 commands and the Q3 scenario/data description later.
- [ ] Code quality: work through `CODE_IMPROVEMENTS.md` (review of 2026-11-04). Step 0 (snapshot and compare
      outputs) comes first; every later step must leave all CSV outputs unchanged.
- [x] Done: one parametrized model for R/I/C (`DispatchConfig` + `CommunityDispatch`); outputs saved as CSV, PDF and PNG
      under `results/<community>/<day>/`; validation V1–V11 passing on d1–d7; data tracked (`#data/` in `.gitignore`).

## Q1 — R, I, C (29 pts)

- [x] Review the pasted community-contract subsection (Codex, 2026-11-08): formulation/numbers agree; corrections
      supplied in chat for congestion-rent interpretation and benchmark-dependent member gains; report application pending.
- [x] Review the pasted individual-contract subsection (Codex, 2026-11-08): corrections supplied in chat for
      prescribed shares, below-cap binding counts and the evidence for unavoidable individual excess; report application pending.
- [x] Prepare Overleaf revision steps from the 2026-11-08 report snapshot (Codex).
  - Compare the supplied PDF with RESULTS, DECISIONS, NOTATION and current comparison outputs.
  - Give section-specific edits, numerical replacements and figure choices in chat; no report files or formulation changes.
  - Check quoted values against registered outputs and record the handoff in LOG; Overleaf implementation stays pending.
- [x] R, I, C implemented and validated. Base costs reproduce. R's energy above the cap is 66.30 kWh under the
      least-exceedance selection (D13).
- [x] Metrics with formula, reference and viewpoint: `src/experiments.py` docstring and DECISIONS D12.
- [~] **Sensitivity study over contract terms (R-Q1-008, mandatory).** β and cap tightness f are the main study; α is
      a check. Commands `question1_sweep_{discount,cap,penalty}`; 1-D panels with R/I/C on the same axes.
      Code done and reproduced; §1.5 still to be written in Overleaf (numbers in RESULTS.md, thresholds approximate).
  - **Hypotheses, recorded 2026-11-04 BEFORE the first run:**
    - H-β: R is flat (no contract). I and C fall roughly linearly in β, with a slope set by their tariffed volume. C beats
      R above a break-even β*_C in (0, 0.75). I beats R only near β → 1, or never. The DSO metrics barely move with β.
    - H-cap (f from 0.8 to 5): tightening raises the cost of I and C. C keeps the import at the cap until its flexibility
      is used up, then pays penalties. I exceeds earlier, because members cannot pool their caps. As the cap loosens,
      C tends to the no-cap C (302.9 DKK). R's exceedance grows as the cap tightens.
    - H-α (0.25 to 20): below α ≈ the largest hourly cap rent, the community pays the penalty instead of shifting.
      Above it, α changes nothing. This justifies α = 10.
  - **Outcomes** (thresholds are bisected bracket midpoints, see RESULTS.md):
    - H-β **partly confirmed.** β* ≈ 0.484, and I never beats R on the tested range. The peak and the exceedance are flat
      in β. But costs are concave piecewise linear, not linear, and the dispatch changes (C imports 165.42 → 184.17 kWh).
    - H-cap **partly confirmed.** C pays above f ≈ 1.139 and I above f ≈ 1.847. C can physically meet the cap from
      ≈ 0.875 but only chooses to from ≈ 0.880 (f = 0.88 still exceeds by 0.051 kWh, by choice). I's base exceedance is
      unavoidable, and I meets the cap only from ≈ 2.477. C's cap is economically slack from ≈ 5.854. *Surprises:* for
      f ≥ 4 C's peak exceeds R's; members IR vs R go from 3 (base) to 16 (f ≥ 2.5).
    - H-α **confirmed.** C meets the cap from α ≈ 4.310 ≈ τ̃^imp + max μ. I beats R only for α ≲ 1.496.
- [~] **Settlement analysis (R-Q1-009/023).** `question1_compare` gives both benchmarks, the IR flags, the slope × asset
      matrix with its benefit decomposition, the rent and two figures. Slope **and** assets jointly decide who gains, and
      the answer depends on the benchmark (3 / 8 / 3 vs R / I / both). §1.3.3 still to be written in Overleaf.
- [!] **Report update (human, Overleaf):**
  - Table 5 / §1.1.3: change R's exceedance from 66.70 to 66.30 kWh.
  - Write §1.3.3 and §1.5 (text supplied in chat).
  - Replace the nomenclature (R-Q1-016).
- [ ] Report synthesis: recommendations for the DSO, the community manager and the members.

## Q2 — DP (34 pts)

- [x] Document the three Q2 pricing formulations in `MATH.md`.
  - Cover the existing appliance and soft-cap equations, member best responses, the manager objective,
    budget balance, IR and a generic KKT/MILP reformulation; identify unresolved implementation choices.
  - Check equations against `MemberModel`, Q1 contract decisions and the assignment; no experiments or
    formulation changes are planned, so no experimental hypothesis is needed.
- [ ] Member best response to x_t + KKT (what changes from A1; buy/sell at the same price → PV/battery, budget).
      `MemberModel`'s PV, deviation and battery bounds are variable bounds; they need explicit duals in the KKT system.
- [ ] Manager problem, solution concept (optimistic bilevel), MILP reformulation (big-M or SOS1; strong duality).
- [ ] Implement DP on the shared member interface; validate that it reproduces C; relate x_t to C's duals; find indifferent hours.
- [ ] Variants: DP (cap only) → DP^BB → DP^BB,IR, plus the infeasibility handling (choose and justify).
- [ ] Metrics + the 3-step decomposition results; blocking members.
- [ ] Sensitivity on contract terms: feasibility per step, efficiency cost, blocking members.
- [ ] Indifference discussion (text only).

## Q3 — SDP (37 pts)

- [ ] Step 1: evaluate the deterministic DP prices under drawn scenarios (impact on cost, IR, BB, cap).
- [ ] SDP^E (risk-neutral, constraints in expectation) as one parametrized class; validate N=1 ⇒ DP.
- [ ] ≥2 variants (e.g. SDP^CVaR, SDP^CC / per-scenario); state the model class and size as f(N, |members|).
- [ ] Out-of-sample protocol (≥100 scenarios, fixed seeds); save the scenario sets and seeds to a **tracked**
      `scenarios/` folder (not the ignored `results/`) and document them in the README.
- [ ] N study (convergence + solve time). Sensitivity on ε / CVaR parameter.
- [ ] Recommendation to the manager, conditional on the penalty level and the uncertainty level.

## Final

- [ ] Every number in the report is checked against RESULTS.md. Participation table and AI disclosure updated.
- [ ] README commands verified from a clean clone.
