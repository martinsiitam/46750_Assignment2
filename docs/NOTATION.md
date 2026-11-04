# NOTATION — report symbols ↔ code names

Canonical notation for the implemented Q1 models, settlement and contract sweeps. Add every symbol used
in the report to its nomenclature as well. Numerical results and thresholds belong in RESULTS.md.

_Last updated: 2026-11-04_

## Conventions and indices

- n ∈ 𝒩 indexes members (16 in the base community); code uses string IDs in `community.member_ids`.
- t ∈ 𝒯 = {0,…,23} indexes hours; battery state indices run from 0 through 24.
- Δt = 1 h (`DT` in dispatch, `dt` in MemberModel). Power is in kW = kWh/h; multiply by Δt for kWh.
  CSV fields such as `load` are hourly power in `member_hourly`, but daily energy in `members`.
- Costs and payments are in DKK. The economic objective maximizes surplus, the negative of total cost.
  Positive payments go to the manager; positive benefits mean the stated party gains.
- Below, `data` is one member's `InputData`, `contract = community.contract`, `dispatch` is
  `CommunityDispatch`, and `result` is its `DispatchResult`.

## Model names (superscripts)

| Report | Meaning | Code |
|---|---|---|
| R | No contract, full tariffs, own meters | `CONFIGS["R"]` / `solve_reference` |
| I | Individual contracts (own cap κ_n P̄^DSO) | `CONFIGS["I"]` / `solve_individual` |
| C | Community contract, central dispatch, dual settlement | `CONFIGS["C"]` / `solve_community` |
| C^R-limit | Validation: shared meter, no cap, β = 0, tariffs on own flows; same optimal cost as R | `CONFIGS["C_R_limit"]` |
| C^no-cap | Validation: C without a cap, retaining its discount | `replace(CONFIGS["C"], name="C^no-cap", cap="none")` |
| C^cap-x100 | Validation: C with the prescribed cap multiplied by 100 | `replace(CONFIGS["C"], name="C^cap-x100", cap_scale=100.0)` |
| DP | Dynamic pricing, bilevel → MILP (cap only) | _todo_ |
| DP^BB, DP^BB,IR | + budget balance, + individual rationality | _todo_ |
| SDP^E, SDP^CVaR, SDP^CC | Stochastic DP: expectation / CVaR / chance-constrained | _planned; risk formulations pending_ |

Write model labels as superscripts in mathematical quantities, e.g. C^R for R's cost.
`DispatchConfig.tie_break` selects among economic optima without changing the label: R uses
`min_exceedance`; sweeps select `min_gross_exchange` for I and C. Exported prices come from the economic
solve before the secondary objective (`dispatch.primary_duals`). After a tie-break, `result.model.ObjVal`
and live constraint `.Pi` refer to the secondary problem; use the exported economic cost and prices.

## Market and contract parameters

| Symbol | Meaning | Unit | Code |
|---|---|---|---|
| p_t | Day-ahead price | DKK/kWh | `community.energy_price[t]` |
| τ^imp, τ^exp | Grid tariffs | DKK/kWh | `community.import_tariff`, `.export_tariff` |
| τ̃^imp, τ̃^exp | Discounted tariffs (1−β^DSO)τ | DKK/kWh | `dispatch.tau_imp`, `.tau_exp`; summary `tau_imp`, `tau_exp` |
| β^DSO | Tariff discount | – | `contract.tariff_discount_ratio`; override `DispatchConfig.beta`; resolved `dispatch.beta` |
| α^DSO | Penalty on import above the contracted cap | DKK/kWh | `contract.penalty_DKK_per_kWh`; override `DispatchConfig.alpha`; resolved `dispatch.alpha` |
| P̄^DSO_t | Community cap, including configured scaling | kW | `dispatch.cap_profile`; `result.hourly["cap"]` |
| P̄^DSO_{n,t} | Individual cap κ_n P̄^DSO_t | kW | `contract.individual_capacity_limit_kW[n] * config.cap_scale` |
| κ_n | Prescribed individual share; Σ_n κ_n = 1 | – | `contract.share[n]` |
| E^R | Reference daily gross imports used to calibrate the prescribed flat cap | kWh | Implied by `contract.capacity_limit_daily_energy_kWh / contract.capacity_limit_daily_energy_factor` |
| E^R_{n,net} | Reference member net imports used for the base share rule | kWh | `contract.net_import_in_R_kWh[n]` (when provided) |
| f, f_base | Swept and prescribed cap energy factors | – | Sweep `cap_factor`; `contract.capacity_limit_daily_energy_factor` |
| f / f_base | Multiplicative scale on the loaded community and individual caps | – | `DispatchConfig.cap_scale` |

For the flat 24-hour cap, P̄^DSO = f E^R / (24 Δt); the base factor is 1.3.
The net-energy share rule uses κ_n = E^R_{n,net} / Σ_m E^R_{m,net}. These prescribed quantities need
not equal those of an arbitrary selected R optimum. A changed member mix is rejected by I and C until its
cap and shares are recomputed from its own R (guard in `CommunityDispatch.build()`, V11; R-Q1-011). R forces β = 0 and has no contractual cap, but its imports are evaluated against the same
cap profile for DSO comparisons.

## Member load, PV and battery

| Symbol | Meaning | Unit | Code |
|---|---|---|---|
| ℓ_{n,t}, ℓ^ref_{n,t} | Load, reference load | kWh/h | `var["load"]`, `data.reference_load` |
| ℓ̲_{n,t}, ℓ̄_{n,t}, E^min_n | Hourly bounds, daily minimum | kWh/h, kWh | `data.load_lower_kWh`, `.load_upper_kWh`, `.min_daily_energy_kWh` |
| z_{n,t} | Absolute deviation | kWh/h | `var["abs_deviation"]` |
| L^max_n, L^min_n | Connection load limits | kW | `data.load_max_kWh`, `.load_min_kWh` |
| Δ_n | Allowed hourly deviation from the reference | kW at Δt = 1 h | `data.max_hourly_deviation_kWh` |
| c_{L,n}, c_PV | Disutility slope, PV marginal cost (common PV cost in the base case) | DKK/kWh | `data.linear_disutility`, `.pv_marginal_cost` |
| g_{n,t}, ḡ_{n,t} | PV output, available PV | kWh/h | `var["pv"]`, `data.pv_available` |
| p^ch_{n,t}, p^dis_{n,t} | Battery charge/discharge | kW | `member.var["battery_chg"][t]`, `["battery_dis"][t]` |
| s_{n,t} | Stored energy at the start of hour t | kWh | `member.var["battery_soc"][t]` |
| S̄_n | Battery energy capacity | kWh | `data.battery_capacity_kWh` |
| P̄^ch_n, P̄^dis_n | Charge and discharge power limits | kW | `data.battery_max_charge_kW`, `.battery_max_discharge_kW` |
| η^ch_n, η^dis_n | Charge and discharge efficiencies | – | `data.battery_charging_efficiency`, `.battery_discharging_efficiency` |
| s^init_n | Initial stored energy | kWh | `data.battery_initial_soc_kWh` |
| q_{n,t} | Net demand ℓ + p^ch − g − p^dis; positive for net consumption | kW | `member.net_load[t]`; `result.member_hourly["net_load"]` |

`var` denotes `member.var`. Bounds are ℓ̲ = max(L^min, ℓ^ref−Δ) and ℓ̄ = min(L^max, ℓ^ref+Δ).
The battery obeys s_{n,t+1} = s_{n,t} + Δt(η^ch_n p^ch_{n,t} − p^dis_{n,t}/η^dis_n),
with s_{n,24} = s_{n,0} = s^init_n. The exported `member_hourly["soc_end"]` at hour t is **s_{n,t+1}**.
Battery variables are absent for members without a battery; their exported charge, discharge and SoC are zero.

## Meter flows and dual prices

| Symbol | Meaning | Unit | Code |
|---|---|---|---|
| i_{n,t}, e_{n,t} | Gross member import/export at an own meter (R, I) | kW | `dispatch.member_meters[n].imp[t]`, `.exp[t]` |
| u_{n,t}, v_{n,t} | Below-cap and excess member import (I); i = u + v | kW | Member `_Meter.below[t]`, `.excess[t]` |
| P^imp_t, P^exp_t | Shared connection-point import/export (C) | kW | `dispatch.shared.imp[t]`, `.exp[t]` |
| U_t, V_t | Below-cap and excess shared import (C); P^imp = U + V | kW | Shared `_Meter.below[t]`, `.excess[t]`; hourly `excess` exports V |
| λ_t | C's internal settlement price, dual of the energy balance | DKK/kWh | `result.hourly["internal_price"]`; saved primary dual of `dispatch.con["balance"][t]` |
| μ_t | Marginal surplus from one more kW of shared cap in hour t | DKK/kW | `result.hourly["cap_dual"]`; saved primary dual of `dispatch.shared.con_cap[t]` |

C's balance is Δt(Σ_n q_{n,t} − P^imp_t + P^exp_t) = 0. The cap constraint is U_t ≤ P̄^DSO_t,
so μ_t ≥ 0 under the maximization convention. Its equivalent price contribution is μ_t/Δt;
DKK/kW and DKK/kWh values are numerically equal for Δt = 1 h. For the capped C model,
p_t−τ̃^exp ≤ λ_t ≤ p_t+α^DSO.

In `result.hourly`, `import` and `export` denote shared flows for C and **sums of gross own-meter flows**
for R/I. In C's `member_hourly`, `import` = max(q,0) and `export` = max(−q,0) are derived member flows,
not separate DSO meters. They need not sum to C's shared gross flows because members can exchange internally.

## Costs, settlement and individual rationality

Use M ∈ {R,I,C} as the model superscript. Cost and benefit notation below makes the reference explicit.

| Symbol | Definition / meaning | Code |
|---|---|---|
| C^loc_n | Δt Σ_t (c_{L,n} z_{n,t} + c_PV g_{n,t}) | `member.local_cost`; `result.members["local_cost"]` |
| G^M | External grid bill (energy + tariffs + penalties) | `result.summary["grid_bill"]` |
| C^M | Total economic cost Σ_n C^loc_n + G^M | `result.summary["total_cost"]` (negative primary surplus optimum) |
| C^R_n, C^I_n | Member local cost plus its own grid bill | R/I `result.members["total_cost"]` |
| π_n | Payment to the manager: Δt Σ_t λ_t q_{n,t} | C `result.members["internal_payment"]`; comparison `payment_C` |
| C̃_n | Settled member cost under C: C^loc_n + π_n | C `result.members["total_cost"]`; comparison `settled_C` |
| B | Manager budget: Σ_n π_n − G^C | `result.summary["manager_budget"]` |
| ΔC^{C\|R}_n, ΔC^{C\|I}_n | Member benefits C^R_n−C̃_n and C^I_n−C̃_n | Comparison `benefit_vs_R`, `benefit_vs_I` |
| IR^R_n, IR^I_n | C̃_n ≤ C^R_n or C̃_n ≤ C^I_n | Comparison `IR_R`, `IR_I`; both in `IR_both` |
| ΔC^{M\|R} | Community saving C^R−C^M | Sweep `value_vs_R` |
| ΔC^{C\|I} | Pooling value C^I−C^C | Sweep `pooling_value`; comparison scalar `saving_C_vs_I` |

Monetary quantities are in DKK; IR flags are Boolean. Code applies `IR_TOL = 1e-6` DKK.
For C, Σ_n C̃_n = C^C + B: settled member costs do not generally sum to the economic objective.
For shared-tariff C, complementary slackness gives B = Σ_t P̄^DSO_t μ_t. The exported `congestion_rent`
computes this identity with `DT = 1` and the magnitude of the saved cap dual. Budget balance means B = 0;
a positive budget is a manager surplus.

On a capped meter the hourly bill is
Δt[p_t(i_t−e_t) + τ̃^imp u_t + τ̃^exp e_t + α^DSO v_t]. Excess pays the penalty **instead of** the
discounted import tariff; its marginal price is p_t+α^DSO. Without a cap, u = i and v = 0.
Summary fields `energy_cost`, `tariff_cost`, `penalty_cost` partition G^M.

## DSO and sweep metrics

Let I^M_t denote the aggregate import in `result.hourly["import"]`, and
a^M_t = max(I^M_t−P̄^DSO_t,0) (`hourly["above_cap"]`). The same cap profile is used for all models
at each sweep point. These are comparison metrics even for R, which has no contract.

| Quantity | Definition / interpretation | Unit | Code |
|---|---|---|---|
| E^imp,M, E^exp,M | Daily metered imports and exports, summed with Δt | kWh | `daily_import`, `daily_export` |
| P^peak,M | max_t I^M_t | kW | `peak_import` |
| E^above,M | Δt Σ_t a^M_t | kWh | `energy_above_cap` |
| H^above,M | Number of hours with a^M_t > CAP_TOL_KW | h (one-hour intervals) | `hours_above_cap` |
| a^max,M | max_t a^M_t | kW | `max_exceedance` |
| Penalised excess | I: Δt Σ_n,t v_{n,t}; C: Δt Σ_t V_t; R: zero | kWh | `penalised_excess_kWh` |
| Minimum possible excess | Minimum penalised excess over appliance-feasible schedules, ignoring economic cost | kWh at Δt = 1 h | Sweep `min_possible_excess`; R row is NaN |
| Exceedance removed | E^above,R − E^above,M | kWh | Sweep `exceedance_removed` |
| Peak reduction | 100(P^peak,R−P^peak,M)/P^peak,R | % | Sweep `peak_reduction_pct` |
| DSO revenue | Tariffs + penalties, excluding day-ahead energy | DKK | Sweep `dso_revenue` |
| Revenue forgone | DSO revenue in R minus revenue in M | DKK | Sweep `revenue_forgone` |
| Cost per kWh removed | Revenue forgone / exceedance removed (NaN if denominator ≤ 1e-6 kWh) | DKK/kWh | Sweep `cost_per_kWh_removed` |
| Load deviation | Δt Σ_n,t abs(ℓ_{n,t}−ℓ^ref_{n,t}) | kWh | `load_deviation_kWh` |
| Simultaneous exchange | Δt Σ_meters,t min(import, export) at each modelled meter | kWh | `simultaneous_exchange_kWh` |

For I, penalised member excess can be positive while aggregate exceedance is zero: spare capacity at another
member cannot offset an individual contract violation. Physical feasibility (minimum possible excess) and
economically chosen exceedance are separate quantities.

`hours_at_or_above_community_cap` compares aggregate imports against the cap. Constraint-binding metrics
instead test the **below-cap** variables: `hours_shared_cap_binding`, `member_hours_individual_cap_binding`
and `hours_any_individual_cap_binding`. They do not measure violations or guarantee a strictly positive dual.

Sweep parameters are `beta` (β^DSO), `cap_factor` (f) and `alpha` (α^DSO). Threshold output carries
`event`, `value`, `lower`, `upper`, `holds_at`, `fails_at`, `method` and `direction`. For a bisected transition,
`value` is the approximate bracket midpoint (write it with ≈); the condition is verified true at `holds_at` and false
at `fails_at`. `BISECT_TOL = 1e-3` is the bracket width tolerance in the swept parameter's units.
Monotonicity inside that bracket is assumed. “Always/never” refers to the sampled grid.
Hourly exceedance uses `CAP_TOL_KW = 1e-4` kW; aggregate compliance and physical-feasibility events use
`COMPLY_TOL_KWH = 1e-4` kWh. The sweep's zero-rent event uses `congestion_rent ≤ 1e-6` DKK;
it does not assert that every cap constraint has strict slack.

## Reserved Q2/Q3 notation

- x_t: posted uniform member price (DKK/kWh), distinct from C's dual λ_t.
- ω ∈ Ω: proposed joint-scenario index; N_s = size of Ω distinguishes scenario count from member set 𝒩.
- θ_{n,ω}: proposed member profile perturbation; do not reuse κ_n (individual cap share) for its distribution shape.
- ε: chance-constraint violation probability. Qualify the CVaR confidence level (e.g. α^CVaR) to distinguish
  it from the DSO penalty α^DSO.

Finalize scenario and risk symbols with their formulations and code mappings when Q2/Q3 are implemented.

## Known inconsistencies to fix in the report nomenclature

- The battery appears as b_t, B^cap, B^chg, b^chg_t, f^chg_t (nomenclature, from A1), but §1.1.2 uses s_{n,t}, S̄_n, P̄^ch_n, p^ch_{n,t}.
  **Use the §1.1.2 symbols.** Binaries f^chg/f^dis are not used in A2 models.
- s_t means both "shortfall" (A1 leftover) and stored energy. Remove the shortfall symbols (c^Q, c^P, s_t, C^disc) unless they are used.
- Use Δ_n for the hourly load allowance and Δt for the time-step length; remove competing δ_t / δ_ℓ labels.
- A1 multipliers (α^±_t, β^±_t, γ, L_t, q_t as the dual function) clash with α^DSO, β^DSO and q_{n,t} (net consumption). Rename or drop.
- Reserve μ_t for the shared cap dual; give future appliance KKT multipliers distinct indices/superscripts.
- Add the settlement, reference-specific benefits and sweep metrics actually used in the report.
  Updating this file does not update the live Overleaf nomenclature (R-Q1-016).
