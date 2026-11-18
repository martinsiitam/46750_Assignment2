# NOTATION — report symbols ↔ code names

Canonical notation for the implemented Q1 models, settlement and contract sweeps. Add every symbol used
in the report to its nomenclature as well. Numerical results and thresholds belong in RESULTS.md.

_Last updated: 2026-11-18_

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
| R | No contract, full tariffs, own meters | `CONFIGS["R"]` |
| I | Individual contracts (own cap κ_n P̄^DSO) | `CONFIGS["I"]` |
| C | Community contract, central dispatch, dual settlement | `CONFIGS["C"]` |
| C^R-limit | Validation: shared meter, no cap, β = 0, tariffs on own flows; same optimal cost as R | `CONFIGS["C_R_limit"]` |
| DP | Dynamic pricing: posted uniform price, members respond optimally, welfare maximised (optimistic), cap only | `PRICING_CONFIGS["DP"]` |
| DP^BB | DP + budget balance Σ_n π_n = G | `PRICING_CONFIGS["DP_BB"]` |
| DP^BB,IR | DP^BB + hard individual rationality vs R | `PRICING_CONFIGS["DP_BB_IR"]` |
| DP^BB,IR-fee | DP^BB + IR with a fixed daily fee F_n per member on top of the uniform price, Σ_n F_n = 0 (D19) | `PRICING_CONFIGS["DP_BB_IR_fee"]` |
| SDP^E, SDP^CVaR, SDP^CC | Stochastic DP: expectation / CVaR / chance-constrained | _planned; risk formulations pending_ |

Figures name the models in plain words (`MODEL_NAMES` in `src/plotting.py`): R "No contract", I "Individual
contracts", C "Community contract, central dispatch", DP "Dynamic pricing", DP^BB "Dynamic pricing, balanced
budget", DP^BB,IR "Dynamic pricing, balanced budget, nobody worse off", DP^BB,IR-fee "Dynamic pricing, balanced
budget, member fees". Captions in the report can give the symbol next to the plain name.

Write model labels as superscripts in mathematical quantities, e.g. C^R for R's cost. Where a model has several
optimal schedules, the reported schedule is the one Gurobi returns (D13); costs are unique.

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
| x_n, 𝒳_n | Member n's schedule (ℓ, z, g, p^ch, p^dis, s) and the set of schedules meeting its household constraints | `MemberModel.build()` |
| W^M | Community surplus −Σ_n C^loc_n − G^M = −C^M, the objective every Q1 model maximises (the members' utility is −C^loc_n) | `result.model.ObjVal` |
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
| Exceedance removed | E^above,R − E^above,M | kWh | Sweep `exceedance_removed` |
| Peak reduction | 100(P^peak,R−P^peak,M)/P^peak,R | % | Sweep `peak_reduction_pct` |
| DSO revenue | Tariffs + penalties, excluding day-ahead energy | DKK | Sweep `dso_revenue` |
| Load deviation | Δt Σ_n,t abs(ℓ_{n,t}−ℓ^ref_{n,t}) | kWh | `load_deviation_kWh` |
| Load deviation of a slope class | The same sum over the members with slope c_L only | kWh | `load_deviation_kWh_slope_<c_L>`, e.g. `_slope_0.25` |

For I, penalised member excess can be positive while aggregate exceedance is zero: spare capacity at another
member cannot offset an individual contract violation.

`hours_at_or_above_community_cap` compares aggregate imports against the cap. Constraint-binding metrics
instead test the **below-cap** variables: `hours_shared_cap_binding`, `member_hours_individual_cap_binding`
and `hours_any_individual_cap_binding`. They do not measure violations or guarantee a strictly positive dual.

Sweep parameters are `beta` (β^DSO), `cap_factor` (f) and `alpha` (α^DSO). The break-even table has the columns
`event`, `value`, `lower`, `upper` and `direction`. `lower` and `upper` are the two grid points around a change;
for "value_vs_R = 0", `value` is the linear interpolation between them (write it with ≈). "Always/never" refers to
the sampled grid. Hourly exceedance uses `CAP_TOL_KW = 1e-4` kW; "meets the cap" uses `MEETS_CAP_KWH = 1e-4` kWh.

## Dynamic pricing (Q2)

Member n's response to the posted prices is a linear program (minimisation). Its duals are explicit variables of the
MILP, created in `MemberKKT` with the names below (prefixed by the member id). They are distinct from C's λ_t and μ_t.

| Symbol | Meaning | Unit | Code |
|---|---|---|---|
| x_t | Posted uniform member price; p_t − τ̃^exp ≤ x_t ≤ p_t + α^DSO (D17) | DKK/kWh | `DynamicPricing.price[t]`; DP `hourly["internal_price"]` |
| λ^C_t | C's internal price at the same contract terms (comparison) | DKK/kWh | DP `hourly["internal_price_C"]` |
| σ̲_{n,t}, σ̄_{n,t} | Duals of the hourly load limits | DKK/kWh | `dual_load_min[t]`, `dual_load_max[t]` |
| ν_n | Dual of the daily minimum: the member's value of one more kWh of daily need | DKK/kWh | `dual_daily_energy` |
| ζ⁺_{n,t}, ζ⁻_{n,t} | Duals of deviation ≥ load − reference and deviation ≥ reference − load; ζ⁺ + ζ⁻ = Δt c_{L,n} | DKK/kWh | `dual_dev_above[t]`, `dual_dev_below[t]` |
| γ̄_{n,t}, γ̲_{n,t} | Duals of PV ≤ available PV and PV ≥ 0 | DKK/kWh | `dual_pv_max[t]`, `dual_pv_min[t]` |
| ρ̄^ch, ρ̲^ch, ρ̄^dis, ρ̲^dis | Duals of the battery power limits | DKK/kW | `dual_charge_max/min[t]`, `dual_discharge_max/min[t]` |
| ψ̄_{n,t}, ψ̲_{n,t} | Duals of the state-of-charge limits (t = 0…24) | DKK/kWh | `dual_soc_max[t]`, `dual_soc_min[t]` |
| φ_{n,t}, φ^init_n, φ^end_n | Free duals of the battery energy balance, the initial and the end-of-day state of charge; −φ_{n,t} is the value of one more kWh stored at the end of hour t (interior charging: x_t = −η^ch φ_{n,t}) | DKK/kWh | `dual_storage[t]`, `dual_soc_initial`, `dual_soc_final` |
| D_n | Dual objective of member n's LP (linear in the duals) | DKK | `MemberKKT.dual_objective` |
| π_n | Payment Δt Σ_t x_t q_{n,t} = D_n − C^loc_n (strong duality, D16) | DKK | `members["internal_payment"]`; linear form `MemberKKT.payment` |
| C^R_n | IR benchmark: the member's cost under R, the community's outside option (D18) | DKK | `members["cost_R"]` |
| C^fin_n | Member n's final cost: C^loc_n + π_n, plus F_n in the fee step (own cost under R and I) | DKK | `q2_analysis._model_row` (`final_cost`) |
| s^IR_n | IR shortfall of member n before any fee: max(0, C^loc_n + π_n − C^R_n), up to 1e-6 DKK counted as zero; s^IR_n > 0 marks a blocking member of the variant itself | DKK | `members["ir_shortfall"]`; the variant's summary `ir_shortfall_total`, `blocking_members` and `n_IR_R` (before fees; `n_IR_R_after_fee` after). The Q2 comparison (`q2_analysis`: `n_IR_R`, `n_IR_I`, `shortfall_vs_R`, `blocking_members`) uses C^fin_n instead |
| F_n | Fixed daily fee of member n in DP^BB,IR-fee (> 0 pays extra, < 0 rebate), set after the solve (the MILP holds only Σ_n (C^loc_n + π_n) ≤ Σ_n C^R_n): F_n = −s^IR_n + (Σ_m s^IR_m) × g^IR_n / Σ_m g^IR_m, with g^IR_n = max(0, C^R_n − C^loc_n − π_n) the member's gain; F_n = 0 for all n when Σ_m g^IR_m = 0 (then every s^IR_n = 0) | DKK | `members["fee"]`, `members["cost_after_fee"]`; summary `fees_transferred` = Σ_n s^IR_n |
| W_t | Unused cap at the connection point in hour t (DP^BB variants): cap minus the below-cap import U_t; SOS1 with the excess, and import SOS1 with export (D21) | kW | `community_unused_cap[t]` (pricing model only) |
| G^net | Grid bill rebuilt from the net demand (import = positive part, export = negative part, excess = import above the cap); budget against it = payments − G^net | DKK | summary `grid_bill_from_net_demand`, `manager_budget_from_net_demand` |

DP's budget B = Σ_n π_n − G (summary `manager_budget`). BB means B = 0. Without BB, B depends on which optimal prices
are returned, because the payments are not in DP's objective. At C's supporting prices x = λ^C it equals C's
congestion rent Δt Σ_t P̄^DSO_t μ_t; the saved DP solution uses these prices because its search starts from C (D20).
The DP summary also carries `cost_gap_vs_C` (C^DP − C^C at the same terms),
`max_price_diff_vs_C`, `n_IR_R`, the KKT residuals (`max_complementarity_residual`, `max_strong_duality_residual`),
`mip_gap` and `n_sos` (number of complementarity pairs).

**Indifferent member-hour:** at the posted prices, member n has several equally cheap schedules that differ by more
than `INDIFFERENCE_TOL_KWH` (1e-4 kWh) in hour t, in its load, PV output or battery use (charging − discharging).
Found by `indifferent_member_hours` and exported in `member_hourly["indifferent"]` (which quantities) and the summary
`indifferent_member_hours`. The optimistic manager picked one of these schedules.

## Reserved Q3 notation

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
