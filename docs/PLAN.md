# PLAN — status board

Status legend: `[ ]` todo · `[~]` in progress · `[x]` done · `[!]` blocked / needs a human decision.
Agents: add sub-bullets with the plan (files, formulation, validation, hypothesis) under an item
before starting it, and update the status when done. Keep this file short: move finished detail to LOG.md.

_Last updated: 2026-11-04_

## Repo hygiene

- [!] `.gitignore` ignores `data/`. The shipped files are already tracked, but **new data files (e.g. the Q3
      scenarios, which are a required deliverable) would be silently ignored**. Decide: remove `data/` from
      `.gitignore`, or save the scenarios elsewhere (e.g. `scenarios/`).
- [ ] `README.md`: write the real README (setup, one command per experiment, data and scenario description).
- [ ] Save Q1 outputs (tables/figures) to `results/<community>/` instead of only printing them.
- [x] Fix the `question1_base` crash (name shadowing in `src/results.py::show_reference_results`). 2026-11-04.

## Q1 — R, I, C (29 pts)

- [x] R, I, C implemented (`src/models/dispatch.py`). The base-case numbers match the report (see RESULTS.md).
- [x] Report §1.1–1.4 drafted (formulations, base-case results, comparison table).
- [ ] Validation: C with no cap, β = 0 and tariffs on own flows reproduces R (needs a switch in `solve_community`).
- [ ] Refactor towards **one parametrized class/function** with switches (contract on/off, individual/shared meter),
      as the assignment recommends. DP/SDP will reuse it.
- [ ] Define metrics with their reference and viewpoint (community: total cost vs R and vs ΣI; DSO: energy above
      cap, peak, hours above cap, import shifted), then put them in the report.
- [ ] **Sensitivity study over contract terms (mandatory, missing from report).** Grids exist in
      `src/experiments.py` (`DISCOUNTS`, `CAP_SCALES`). State a hypothesis first. Candidates: β sweep and cap-scale
      sweep, possibly a β × cap heat map of "worth signing together / alone / not at all".
- [~] Settlement analysis: the numbers exist (manager surplus 163.77 DKK; only C1_PV, C1_PVB, C2_PVB satisfy IR vs both).
      Still needed: analysis **by consumer type** (slope × asset), a figure (benefit per member vs R and vs I,
      grouped by archetype), and an explanation of *why* the dual settlement over-collects (congestion rent at a binding cap).
- [ ] Figures: aggregated import vs cap for R/I/C; internal price vs day-ahead and discounted import/export prices.
- [ ] Report cleanup: nomenclature still has A1 leftovers (c^Q, c^P, s_t shortfall, ℓ̂_t, …) and battery symbols
      that clash with §1.1.2 (b_t, B^cap, b^chg vs s_{n,t}, S̄_n, p^ch). See NOTATION.md.

## Q2 — DP (34 pts)

- [ ] Member best response to x_t + KKT (what changes from A1; buy/sell at the same price → PV/battery, budget).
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
- [ ] Out-of-sample protocol (≥100 scenarios, fixed seeds, saved to disk as a deliverable).
- [ ] N study (convergence + solve time). Sensitivity on ε / CVaR parameter.
- [ ] Recommendation to the manager, conditional on the penalty level and the uncertainty level.

## Final

- [ ] Every number in the report is checked against RESULTS.md. Participation table and AI disclosure updated.
- [ ] README commands verified from a clean clone.
