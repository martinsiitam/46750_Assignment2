# NOTATION — report symbols ↔ code names

Use these symbols in LaTeX drafts and these names in code. Add a row whenever you introduce a symbol;
it must also go into the report's nomenclature table. Index n ∈ N = {1..16} = members, t ∈ T = {0..23}.

## Model names (superscripts)

| Report | Meaning | Code |
|---|---|---|
| R | No contract, full tariffs, own meters | `solve_reference` |
| I | Individual contracts (own cap κ_n P̄^DSO) | `solve_individual` |
| C | Community contract, central dispatch, dual settlement | `solve_community` |
| DP | Dynamic pricing, bilevel → MILP (cap only) | _todo_ |
| DP^BB, DP^BB,IR | + budget balance, + individual rationality | _todo_ |
| SDP^E, SDP^CVaR, SDP^CC | Stochastic DP: expectation / CVaR / chance-constrained | _todo_ |

## Symbols used in the report (§1)

| Symbol | Meaning | Unit | Code |
|---|---|---|---|
| p_t | Day-ahead price | DKK/kWh | `community.energy_price[t]` |
| τ^imp, τ^exp | Grid tariffs | DKK/kWh | `community.import_tariff`, `.export_tariff` |
| τ̃^imp, τ̃^exp | Discounted tariffs (1−β^DSO)τ | DKK/kWh | `import_tariff` (local, in dispatch.py) |
| β^DSO, α^DSO | Tariff discount, penalty | –, DKK/kWh | `contract.tariff_discount_ratio`, `.penalty_DKK_per_kWh` |
| P̄^DSO_t, P̄^DSO_{n,t}, κ_n | Community cap, individual cap, share | kW, – | `contract.capacity_limit_kW`, `.individual_capacity_limit_kW[n]` |
| ℓ_{n,t}, ℓ^ref_{n,t} | Load, reference load | kWh/h | `var["load"]`, `data.reference_load` |
| ℓ̲_{n,t}, ℓ̄_{n,t}, E^min_n | Hourly bounds, daily minimum | kWh/h, kWh | `data.load_lower_kWh`, `.load_upper_kWh`, `.min_daily_energy_kWh` |
| z_{n,t} | Absolute deviation | kWh/h | `var["abs_deviation"]` |
| c_{L,n}, c_PV | Disutility slope, PV marginal cost | DKK/kWh | `data.linear_disutility`, `.pv_marginal_cost` |
| g_{n,t}, ḡ_{n,t} | PV output, available PV | kWh/h | `var["pv"]`, `data.pv_available` |
| p^ch, p^dis, s_{n,t} | Battery charge/discharge, stored energy | kW, kWh | `var["battery_chg"]`, `["battery_dis"]`, `["battery_soc"]` |
| S̄_n, P̄^ch_n, P̄^dis_n, η^ch, η^dis, s^init | Battery parameters | kWh, kW, – | `data.battery_*` |
| i_{n,t}, e_{n,t} | Member import/export (R, I) | kWh/h | `imports[n][t]`, `exports[n][t]` |
| u_{n,t}, v_{n,t} / U_t, V_t | Below-cap / excess import (I / C) | kWh/h | `below_cap`, `excess` |
| q_{n,t} | Net consumption | kWh/h | `member.net_load[t]` |
| P^imp_t, P^exp_t | Community import/export | kWh/h | `imports[t]`, `exports[t]` in `solve_community` |
| λ_t | Internal (dual) price of C's balance | DKK/kWh | `prices[t]` (`balance[t].Pi`) |

## Known inconsistencies to fix in the report nomenclature

- The battery appears as b_t, B^cap, B^chg, b^chg_t, f^chg_t (nomenclature, from A1), but §1.1.2 uses s_{n,t}, S̄_n, P̄^ch_n, p^ch_{n,t}.
  **Use the §1.1.2 symbols.** Binaries f^chg/f^dis are not used in A2 models.
- s_t means both "shortfall" (A1 leftover) and stored energy. Remove the shortfall symbols (c^Q, c^P, s_t, C^disc) unless they are used.
- δ_t (A1 energy deviation) vs δ_ℓ (§1.1.2, hourly allowance) vs Δ (assignment text). Pick one for the hourly allowance (suggest Δ).
- A1 multipliers (α^±_t, β^±_t, γ, L_t, q_t as the dual function) clash with α^DSO, β^DSO and q_{n,t} (net consumption). Rename or drop.
