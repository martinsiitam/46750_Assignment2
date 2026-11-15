# REVIEW — open review findings

Scope: models, code, validation and numerical experiments.
Only unresolved, currently relevant findings belong here. Delete verified fixes; history lives in git.
Status: `[ ]` open · `[~]` fix awaiting verification · `[!]` blocked or accepted risk.
IDs are never reused. **Next free numeric ID: 036**.

## Open findings

### [ ] R-Q2-035 · Low · SOS1 model size omits the new manager conditions
- Evidence: `_add_exact_grid_bill` adds two SOS1 pairs per hour, but `pricing.py` still sets `n_sos` from member
  KKT pairs only. The BB variants therefore underreport their total by 48 SOS1 pairs on the 24-hour base case.
- To close: report the actual model SOS count, or explicitly distinguish member pairs from manager pairs in the
  saved summary and console output. Verify the totals when the user runs the corrected model.

### [~] R-Q2-033 · High · Budget balance can be satisfied by charging penalties below the cap
- Evidence: `src/models/dispatch.py:74-77` only imposes import = below + excess and below <= cap. The objective
  makes this split exact in Q1, but `src/models/pricing.py:89-91` also equates the bill to member payments.
  With C's base dispatch/prices fixed, the Q2 model admits 16.583929 kWh of penalised excess despite zero cap
  exceedance: its bill rises from the physical 179.000150 to 342.766445 DKK and it reports BB; the true surplus
  remains 163.766295 DKK. Member complementarity and payment residuals still pass.
- To close: enforce excess = max(import - cap, 0) independently of the objective in every BB variant; e.g. SOS1
  between excess and unused below-cap allowance. Validate physical billing in addition to member optimality.
- Fix (Claude, 2026-11-15): `pricing.py` `_add_exact_grid_bill` adds SOS1(excess, unused cap) per hour in every BB
  variant (D21); the bill rebuilt from the net demand is saved and `validate_q2` checks DP^BB against it. Q1 code
  unchanged. User's runs 2026-11-15: `validate_q1` and `validate_q2` pass (`Q2-BB-real-bill` +5.5e-08 DKK);
  `question2_dp_bb` has no penalised import below the cap (0.00 kWh) and the same cost, 372.18 DKK.

### [~] R-Q2-034 · High · Simultaneous meter import/export can dissipate the manager's surplus
- Evidence: `src/models/dispatch.py:68-69,129-132` allows both shared meter directions at once. Even with the
  below-cap/excess split fixed correctly for gross import, C's base member dispatch/prices admit a 16.214485 kWh
  import/export round-trip that consumes the 163.766295 DKK surplus and satisfies the model's BB equation.
  Net demand and every member optimum are unchanged. Fixing R-Q2-033 alone therefore leaves a second route.
- To close: make shared-meter import/export mutually exclusive in the pricing MILP (e.g. SOS1), or use an exact
  connection-point billing function of net demand. Check BB against the independently reconstructed physical bill.
- Fix (Claude, 2026-11-15): SOS1(import, export) per hour at the shared meter in every BB variant (D21), together
  with R-Q2-033's fix and the same rebuilt-bill check. User's run 2026-11-15: no hour of `question2_dp_bb`
  imports and exports at once; payments equal the rebuilt bill, 176.20 DKK.

### [ ] R-Q2-029 · High · Q2 contract sensitivity study is not yet verified complete
- The cap-study output `results/Q2/sweeps/d1/cap.csv` does not exist yet (only the user runs the models).
- To close: the user runs `python main.py --question question2_sweep_cap --visuals`; then validate the results and
  register each step's efficiency cost, member outcomes and solver status in RESULTS.md. Distinguish proven
  infeasibility from a time limit without an incumbent.
