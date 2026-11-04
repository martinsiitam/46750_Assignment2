# DECISIONS — modelling choices and their justification

The assignment grades modelling choices (Mathematical models) and their justification (Writing).
Every non-obvious choice is recorded here **before** results based on it go into the report.
Format: ID · question · choice · why · where in the code · where in the report.

| ID | Q | Choice | Why | Code | Report |
|---|---|---|---|---|---|
| D01 | all | Battery end-of-day SoC is cyclic: s_24 = s_0 = 50 % | Prevents the optimizer from draining the battery for free at the end of the horizon. The day is then repeatable, and it is the same in all models, so the comparisons are fair | `src/models/member.py` (`soc_terminal`) | §1.1.2 eq. (4d) |
| D02 | all | Absolute deviation is linearized with z ≥ ±(ℓ − ℓ^ref), z ≥ 0 | Keeps every member problem an LP (strong duality holds, KKT is usable in Q2). Since c^L > 0, z = \|ℓ − ℓ^ref\| at the optimum | `member.py` (`deviation_pos/neg`) | eq. (3c–d) |
| D03 | all | Load bounds and the daily minimum are explicit constraints, not variable bounds | Their duals are needed (μ, α^±) for interpretation and for the Q2 KKT | `member.py` | — |
| D04 | I, C | The cap is soft: import = below-cap u + excess v, u ≤ cap, v penalised with α^DSO | This matches the contract (penalty on every kWh above the cap). It requires α^DSO > τ̃^imp so that u is used before v (checked in code) | `dispatch.py` | eq. (8–9), (11) |
| D05 | I | Individual caps use the contract file's shares κ_i (net-energy rule), not shares recomputed in code | The base case is given by the file. **TODO:** check that they equal eq. (6) computed from our R schedule, and recompute when the member mix changes | `community.contract.individual_capacity_limit_kW` | eq. (6) |
| D06 | C | Internal settlement price = dual (Pi) of the community balance, written in energy units, with maximization | The assignment prescribes the dual settlement for C. Writing the balance in energy units gives the price directly in DKK/kWh | `dispatch.py::solve_community` | §1.3.2 |
| D07 | all | No export cap | The contract file has none in the base case | — | — |

## Open decisions (need a human choice)

- Q2: big-M vs SOS1 for the complementarity conditions; how to choose M (bounds from the data) and how to verify it isn't binding.
- Q2: infeasibility handling for BB+IR with uniform prices (per-member discrimination vs soft IR with a penalty vs relaxed BB).
- Q3: which ≥2 variants beyond SDP^E (CVaR on cost? chance-constrained cap, joint vs individual ε? per-scenario IR?).
