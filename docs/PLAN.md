# PLAN — open code work

Only work that is still to do or in progress. Delete an item once it is done; git keeps the history.
Report writing is handled separately. Numbers go in RESULTS.md, modelling choices in DECISIONS.md, open review
findings in REVIEW.md. Before starting an item, add the files to touch, the formulation change, the validation to
run and the hypothesis of any experiment. Once an experiment has run, move its hypothesis with the outcome to
RESULTS.md (§ Hypotheses and outcomes).

Status: `[ ]` todo · `[~]` in progress · `[!]` blocked / needs a decision.

_Last cleaned: 2026-11-16_

## Q1 — community contract

- [~] Penalty sweep figure `results/Q1/sweeps/d1/penalty.png`: the cap sweep's three panels (cost, energy above the
  cap, peak) on a log α axis. Code done 2026-11-18 (`src/experiments.py`, `src/plotting.py`, `main.py`). Waiting
  for the user's run of `question1_sweep_penalty --visuals`; delete this item once the PNG is checked.

## Q2 — dynamic pricing

- [ ] Open review findings in REVIEW.md. R-Q2-044 (uniform-price IR unresolved) and R-Q2-045 (price bounds) need a
  decision by the user.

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
