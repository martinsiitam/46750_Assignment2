# PLAN — open code work

Only work that is still to do or in progress. Delete an item once it is done; git keeps the history.
Report writing is handled separately. Numbers go in RESULTS.md, modelling choices in DECISIONS.md, open review
findings in REVIEW.md. Before starting an item, add the files to touch, the formulation change, the validation to
run and the hypothesis of any experiment. Once an experiment has run, move its hypothesis with the outcome to
RESULTS.md (§ Hypotheses and outcomes).

Status: `[ ]` todo · `[~]` in progress · `[!]` blocked / needs a decision.

_Last cleaned: 2026-11-15_

## Q2 — dynamic pricing

- [~] Check the user's overnight runs (2026-11-15) and register them in RESULTS.md.
  - Every balanced-budget output since the exact-bill fix (D21): `question2_dp_bb_ir`, `question2_dp_bb_ir_fee`,
    `question2_compare`. In each, `manager_budget_from_net_demand` must be zero for the balanced-budget steps.
  - All Q1 commands and figures, regenerated into the new `results/<question>/<model>/<day>/` layout.
  - Then the reviewer can close R-Q2-033 and R-Q2-034 in REVIEW.md.
- [~] Cap study `question2_sweep_cap` (R-Q2-029): code done, the user runs it overnight.
  - Cap factors f = 0.9, 1.1, 1.3, 1.6, 2.0, 2.5, 3.0. At each point: R, I, C, DP, DP^BB, DP^BB,IR and
    DP^BB,IR-fee, with the solve status (optimal / proven infeasible / no solution within 300 s).
  - Check per solved step: budget against the bill rebuilt from the net demand, members not worse off after the
    fees, KKT residuals. Register the cost of each step, the blocking members and the statuses in RESULTS.md.
  - **Hypotheses (recorded 2026-11-15, before the run):**
    - H-cap-BB: budget balance costs little while payments in the export hours can return the rent. At tight caps
      (f <= 1.0) that is not enough, so DP^BB must distort prices: clearly dearer than C, or no solution. The old
      model (before D21) could have hidden this by inflating the bill.
    - H-cap-IR: one uniform price makes everybody not worse off than R only for loose caps; below a threshold,
      expected under f = 2.25, the members without assets block.
    - H-fee (along the cap): with fees, everybody is not worse off exactly where the community as a whole beats R,
      from about f = 1.14 (the Q1 break-even of C against R).

## Q3 — stochastic dynamic pricing

- [ ] Evaluate deterministic DP prices on generated scenarios: cost, IR, BB and cap exceedance.
- [ ] Implement SDP^E with constraints in expectation using the shared parametrized model; validate one scenario ⇒ DP.
- [ ] Implement at least two additional risk variants, such as SDP^CVaR and SDP^CC, using the same model interface.
- [ ] Implement in-sample and out-of-sample evaluation with at least 100 out-of-sample scenarios and fixed seeds.
      Save scenario sets in a tracked `scenarios/` folder and document the data and seeds in README and RESULTS.
- [ ] Implement the scenario-count study: common out-of-sample set, nested draws or common random numbers,
      convergence metrics, model sizes and solve times.
- [ ] Implement sensitivity across risk variants on ε or the CVaR parameter, using the same scenario sets.
- [ ] README and `src/README.md`: add the Q3 commands, files and the scenario data description.

## Reproducibility

- [ ] Verify all README experiment commands from a clean clone.
