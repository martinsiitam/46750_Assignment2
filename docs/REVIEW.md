# REVIEW — open review findings

Scope: models, code, validation and numerical experiments.
Only unresolved, currently relevant findings belong here. Delete verified fixes; history lives in git.
Status: `[ ]` open · `[~]` fix awaiting verification · `[!]` blocked or accepted risk.
IDs are never reused. **Next free numeric ID: 053**.

## Meaning of the model names

| Name | Meaning in this review |
|---|---|
| R | No contract. Each member's cost here is its reference for deciding whether it is worse off. |
| C | Central dispatch: the manager directly schedules everyone's appliances to minimize the community's economic cost. |
| DP | Dynamic pricing: one price per hour, the same for every member; members choose their own schedules. |
| BB | Budget balance over the day: the manager's net receipts from members exactly cover the external grid bill. |
| IR | Individual rationality: every member's daily cost, including discomfort and solar production cost, is no higher than its own cost under R. |
| DP^BB | Dynamic pricing with budget balance, without requiring every member to satisfy IR. |
| DP^BB,IR | Dynamic pricing with both BB and IR, using uniform hourly prices alone. |
| DP^BB,IR-fee | The separate fallback with member-specific fixed fees or rebates on top of uniform prices; the fees sum to zero. |

Community economic cost means all members' local costs plus the external grid bill. Payments between members
and the manager redistribute that cost; under BB, the members' combined costs equal the community economic cost.
All costs below are daily DKK; prices are DKK/kWh. A shortfall is the compensation a worse-off member needs
to get back to its R cost. The best solution found is a feasible plan whose optimality may still be unknown.
A certified lower bound is a cost below which no feasible plan can go. The solver gap is the difference between
that bound and the best cost found, expressed as a percentage of the best cost found.

## Open findings

### [ ] R-Q2-044 · High · We still do not know whether uniform prices can make every member no worse off at two tested caps

- **In simple terms:** budget-balanced prices have been found, but at the base case some members still lose.
  The search for different uniform prices that protect everyone timed out. This means "we do not know yet",
  rather than "it is impossible". Fixed fees solve a different problem and do not answer this uniform-price question.
- **Verified evidence:** the standalone base run found no hard-IR solution within 600 s
  ([summary.csv](../results/Q2/DP_BB_IR/d1/summary.csv)); the base comparison also found none
  ([comparison](../results/Q2/compare/d1/summary.csv)). The 300 s cap-study runs give the following
  ([cap.csv](../results/Q2/sweeps/d1/cap.csv)):

| Cap factor f | What is established for DP^BB,IR |
|---|---|
| 0.9 and 1.1 | Infeasible. Even C costs more than R, so BB and protecting every member cannot both hold. |
| 1.3 and 1.6 | Unresolved: no solution found within 300 s. The base factor 1.3 was also unresolved after 600 s. |
| 2.0, 2.5 and 3.0 | Feasible at these tested points; DP^BB already leaves all 16 members no worse off. |

Here f is the cap factor: the hourly cap is 9.39 kW × f / 1.3. A larger f means more import before the penalty applies.

- **Why the infeasibility claim at the tightest caps is sound:** R costs 398.24 DKK in total, while C costs
  458.44 DKK at f = 0.9 and 406.19 DKK at f = 1.1. Any pricing solution costs at least as much as C. With BB,
  keeping every member at or below its R cost would require the combined cost to be at most 398.24 DKK.
- **Why the starting point does not settle the other cases:** the code starts hard IR from the BB solution
  ([pricing.py](../src/models/pricing.py), _start_from). At f = 1.3 and 1.6 that solution leaves only 10 of 16
  members no worse off, with total shortfalls of 84.54 and 17.88 DKK respectively. It is therefore not a feasible
  hard-IR starting solution. Those shortfalls describe the returned prices; they do not prove that the same members
  must lose under every possible uniform price vector, or that these are the smallest achievable shortfalls.
- **Claim needing correction:** RESULTS.md's H-cap-IR outcome places a feasibility threshold between f = 1.6 and
  2.0. That is not established while f = 1.6 is unresolved; report the tested feasible, infeasible and unknown
  points separately.
- **To close (user decides):** either establish feasibility or infeasibility at the unresolved points, or accept
  and document the computational limitation without claiming a proven threshold or unavoidable blocking members.
  One approach is to minimize total IR shortfall while retaining BB, the price limits and member optimality:
  zero shortfall supplies a feasible start for the original welfare model; a reliably positive certified lower
  bound proves that zero shortfall is impossible, subject to numerical tolerances. A positive shortfall in the
  best solution found alone is not a proof.

### [ ] R-Q2-045 · Medium · The price ceiling is active, but its effect on the tight-cap costs has not been proved

- **In simple terms:** the model restricts how high or low the manager may set prices. At the base case it uses
  the maximum allowed price in an export hour to pay money back to members. The conclusions therefore apply
  under these chosen limits. The saved runs do not establish that uniform pricing itself, or the price ceiling
  alone, forces the higher costs found at tighter caps.
- **Notation and meaning:** the implemented restriction is
  $p_t - \tilde{\tau}^{exp} \le x_t \le p_t + \alpha^{DSO}$.

| Symbol | Meaning |
|---|---|
| t | The hour of the day. |
| DSO | Distribution system operator: the local electricity grid company. |
| x_t | The price the manager posts to every member in hour t, for both buying and selling. |
| p_t | The external day-ahead market price in hour t. |
| α^DSO | The grid penalty per kWh imported above the cap: 10.00 DKK/kWh in these runs. |
| τ̃^exp | The discounted grid export tariff: 0.10 DKK/kWh. The grid pays the community p_t minus this tariff for exports. |

- **Verified example:** in hour 19, the market price is 2.50 and the grid export price is 2.40 DKK/kWh.
  The member price is 12.50 DKK/kWh, exactly the ceiling. With 12 kWh exported, the manager pays members
  150.00 DKK net and receives 28.80 DKK from the grid: it returns 121.20 DKK through that hour.
  Hour 20 returns another 40.09 DKK. Together those hours return 161.29 DKK, compared with C's daily manager
  surplus of 163.77 DKK ([hourly.csv](../results/Q2/DP_BB/d1/hourly.csv)).
- **What the 235 DKK calculation means:** the ceiling permits an extra payment above the grid export price of
  at most α^DSO + τ̃^exp = 10.10 DKK per exported kWh. At the saved base export volume of 23.28 kWh, this export
  channel could return at most 235.13 DKK. This calculation holds for that fixed export volume. It is not a bound
  on all redistribution: other schedules can export different amounts, and money can also be returned in import hours.
- **What the tight-cap runs prove:** at f = 0.9 the best BB solution found costs 636.91 DKK, against C's
  458.44 DKK, with a 28% solver gap. At f = 1.1 it costs 487.28 DKK, against C's 406.19 DKK, with a 17% gap.
  Both searches stopped at the time limit. Their lower bounds, calculated from the saved costs and gaps, still
  equal C's costs. In simple terms, cheaper BB solutions have not been ruled out. The extra costs of 178.48 and
  81.10 DKK are costs of the solutions found,
  not proven minimum costs of budget balance ([cap.csv](../results/Q2/sweeps/d1/cap.csv)).
- **To close:** D17 in DECISIONS.md and the model documentation should identify the price limits as a modelling
  choice, explain the verified refund mechanism, and make conclusions conditional on those limits and solver
  bounds. Replace claims that the ceiling has been proved to cause the tight-cap cost increase. An experiment
  with relaxed price limits could test their effect, but is optional if conclusions stay within the evidence.
