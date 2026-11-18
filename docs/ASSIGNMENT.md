# Assignment 2 — condensed brief

Source: `assignment2_46750.pdf` (published 19 Oct 2026, deadline **Fri 4 Dec 2026 23:59**, DTU Learn).
This is a working summary. If it disagrees with the PDF, the PDF wins.

## Grading (100 pts)

| Criterion | Q1 | Q2 | Q3 | Total |
|---|---|---|---|---|
| Mathematical models | 8 | 10 | 12 | 30 |
| Writing | 10 | 10 | 10 | 30 |
| Code | 3 | 3 | 4 | 10 |
| Numerical results | 8 | 11 | 11 | 30 |
| **Total** | 29 | 34 | 37 | 100 |

A criterion fails if a deliverable is missing, wrong, fails its own validation, uses undefined
metrics or metrics without a reference, has unmotivated modelling choices, or **narrates**
figures instead of interpreting them. Numerical results rewards relevance and depth, not the
number of experiments. A wrong formulation that is implemented faithfully loses points under
Models, not Code.

## Report must contain

Nomenclature table (all symbols) · one section per question, written as one argument · short
appendix if needed (KKT derivations, big-M, extended tables, parameters, solver settings) ·
participation table (% per criterion and overall) · AI-use disclosure.
Each question gives: a compact formulation (new symbols defined, only the changes restated),
the motivation for each modelling choice, and the main results with supporting figures/tables.

## Code must contain

A working, documented, structured repo. The README reproduces **every number and figure** with **one
command per experiment**. All data used, **including the generated Q3 scenarios**, is part of
the deliverable and documented in the README. The repo must stay unchanged after the deadline.

## Base case (d1)

- 16 members = {FL_L1..L4: c^L = 0.25, 0.5, 1.0, 2.0 DKK/kWh} × {none, PV, battery, PV+battery}.
- Load: ℓ^ref = L^max·ρ_t, L^max = 3 kWh/h; hourly bounds max(0, ℓ^ref−Δ) ≤ ℓ ≤ min(L^max, ℓ^ref+Δ), Δ = 1 kWh;
  E^min = Σ ℓ^ref (≈16.2 kWh); linear disutility c^L Σ|ℓ−ℓ^ref|.
- PV 3 kW, c^PV = 1.41 DKK/kWh. Battery 2 kWh, 0.75 kW, η = 0.95, SoC0 = 50%; the end-of-day SoC is our choice.
- Tariffs τ^imp = 0.5, τ^exp = 0.4 DKK/kWh. Contract: β^DSO = 0.75, α^DSO = 10 DKK/kWh, no export cap,
  cap P̄^DSO = f·E^R/24 with f = 1.3 (9.39 kW on d1). Individual caps κ_i·P̄^DSO, κ_i ∝ net import in R.
- On d1 the R imports exceed the cap in 9 hours. The cap binds the community in 18 of 24 hours.

## Q1 — Is the community worth forming? (weeks 7)

**Investigate:** How much flexibility can the DSO extract, and under which contract terms (discount,
cap, penalty) is signing worth it for the community as a whole? When are individual and/or
community contracts beneficial? When the community gains, who gains inside it: does every
consumer type gain under the dual settlement of C (vs R and vs I)? Is the manager's budget balanced?

**Must deliver**
- [ ] R, I, C formulated and implemented on the base case; problem class and its consequence for duality stated.
- [ ] **One sensitivity study over the most relevant contract terms**, comparing R, Σ_i I_i and C on metrics
      from two viewpoints, **community** and **DSO**. State the reference model and the viewpoint of each metric.
- [ ] Settlement analysis of C (base case or a variation in which C benefits the community): individual
      rationality per member vs I and vs R, analysed **by consumer type**; manager budget balance analysed.

**Expected insights:** which classes shift, when and in which order as the cap tightens; what the DSO gets
(hours below cap, max exceedance, peak reduction); why C ≤ Σ I always, but not C ≤ R; which terms
separate "worth signing together / alone / not at all"; why community gain ≠ every member's gain.

## Q2 — Can price signals achieve what central dispatch does? (week 7)

The manager posts one internal price x_t per hour, the same for all members. Members self-schedule
(Assignment 1 style) against x_t. The manager pays the DSO (day-ahead price, discounted tariffs,
penalty) at the connection point and knows the members' preferences perfectly. Inspired by Crowley,
Kazempour & Mitridati (2025), Applied Energy 382, 125154; the mechanism "should be adapted".

**Investigate:** How much of C's value and flexibility can uniform hourly prices recover, and which
member property explains this? Can the same prices also redistribute the benefit so that every member prefers
joining (IR)? What does that cost the community? When a uniform price can't do it all, which members block?

**Must deliver**
- [ ] DP: explicit manager and member problems (variables, objective, constraints); solution concept;
      steps of the reformulation to a **MILP** (KKT + big-M/SOS1 and/or strong duality); the manager's
      objective and its implication for the members.
- [ ] Variants DP^z as **one parametrized model**: budget balance (payments = manager's costs at the
      connection point), individual rationality (no member worse off), plus a justified way of handling
      infeasibility (e.g., per-consumer price discrimination, or relaxing requirements).
- [ ] **Mandatory 3-step decomposition:** cap only → + budget balance → + IR. Metrics with reference points,
      compared with the Q1 models: value recovered, impact per member, blocking members and the cost of meeting a requirement.
- [ ] **≥1 sensitivity study on contract terms**: feasibility of each step, efficiency cost, and blocking members along the sweep.
- [ ] Short discussion of **indifference** (no implementation): non-unique best responses, optimistic vs pessimistic manager, practical exposure.

**Suggested steps:** best response and KKT for each member (what changes from A1? buying and selling at the
same price → PV/battery and budget implications) → reformulate → reproduce C? relate x_t to the duals
of C; locate indifferent member-hours → BB/IR variants → sensitivity → recommendation.

## Q3 — How to steer consumers whose response is uncertain? (weeks 8–11)

Prices are posted day-ahead, before the profiles are realised. Each member's reference profile is ρ_t^θ,
with one θ per member, θ ∈ [0.8, 1.2] scaled Beta (κ = 2 → uniform), and the daily minimum follows the profile.
c^L uncertainty is an optional variation. Joint scenarios merge independent per-member draws
(`src/scenario_generation.py`, used as is).

**Investigate:** How should the manager protect against violations of IR and budget balance, and how should it
weigh the risk of high penalties? What does each modelling approach cost in-sample and out-of-sample?

**Must deliver**
- [ ] SDP^z as **one parametrized model**: one price vector, scenario-indexed lower levels, grid
      variables and payments. The base model is **risk-neutral with constraints in expectation**
      (SDP^E), plus **≥2 additional** objective/constraint representations (e.g., CVaR, per-scenario,
      chance constraint SDP^CC with joint or individual ε). For each: formulation (changes only),
      model class, and size as a function of N and the number of members.
- [ ] Deterministic baseline DP on expected parameters.
- [ ] Evaluation in-sample and on **≥100 out-of-sample** joint scenarios; scenarios and seeds reported.
- [ ] Metrics side by side: (i) constraint satisfaction targeted (in-sample) vs achieved (out-of-sample), magnitude
      and/or frequency; (ii) objective targeted vs achieved, with components, **as a distribution**;
      (iii) solution times.
- [ ] **Accuracy vs performance study** (at least on SDP^E): vary N (nested or common random numbers,
      same out-of-sample set), convergence of in- and out-of-sample performance, and the solve-time cost per scenario.
- [ ] **Sensitivity across variants** on the tuning parameter (ε, CVaR α/weight, …), same scenario sets.

**Base values:** N = 5 and 10 in-sample; 100 out-of-sample; seeds reported.

## Validation checks (mandatory: results that fail these are not results)

- [ ] C with no cap, no discount and tariffs on each member's own flows reproduces R.
- [ ] DP reproduces C (optimistic sense) in the base case; x_t relates to C's duals; indifferent member-hours located.
- [ ] Complementarity and strong-duality residuals ≈ 0.
- [ ] With every quantity at one scenario, SDP reproduces DP.
- [ ] Scenario checks: θ within bounds, averages ≈ mean, the daily minimum equals the scenario reference energy, indices recover draws.
- [ ] Out-of-sample magnitude and frequency of violations are reported.

## Sensitivity dimensions allowed (Table 11)

a) member mix (recompute E^R, cap and κ from our own R) · b) day d1–d7 (never mix days) ·
c) contract: β, α, cap scale f'/1.3, split rule for I (name the benchmark, e.g. I^peak) ·
d) member parameters (one factor for all; keep the bounds consistent) · e) model switches (one at a time) ·
f) Q3 uncertainty (set_rule, N, seeds; the same out-of-sample set across models).
State a hypothesis **before** each run. Vary one dimension at a time unless the interaction is the point.
Choose ranges where both regimes appear (cap binding/slack, feasible/infeasible, worth/not worth).

## Figure rules (summary)

Each figure answers one question: "what happens to Y when X changes, and why". Always plot against a reference
(R, I, C, day-ahead price, cap). The caption states the question and the answer. Use the same colour and style for
the same model in every figure. Legends use our superscripts. Prefer two panels sharing the x-axis over
two y-axes. A figure goes in the main text only if an argument needs it.
