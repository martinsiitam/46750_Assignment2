"""Question 2 analysis: the steps of dynamic pricing against the Question 1 models, and the same steps along the cap.

    python main.py --question question2_compare     # base case: R, I, C, DP, DP^BB, DP^BB,IR, DP^BB,IR-fee
    python main.py --question question2_sweep_cap   # the same models for cap factors f = 0.9 ... 3.0

The steps add one requirement at a time: DP (cap only) -> DP^BB (+ budget balance) -> DP^BB,IR (+ individual
rationality with one uniform price) or DP^BB,IR-fee (+ individual rationality with a fixed daily fee per member).
A step that has no solution is recorded with its status, not dropped: whether a requirement can be met is a result.

Metrics (costs in DKK; R at the same contract terms is the reference for individual rationality):
    total_cost           minus the community's welfare (local costs + grid bill)
    cost_vs_C            what the model loses against central dispatch C
    step_cost            what the added requirement costs: cost of this step - cost of the step before it
    value_recovered_pct  share of C's saving over R that the model keeps: 100 (cost R - cost M) / (cost R - cost C);
                         left empty where C does not save money over R (the share would have no meaning)
    manager_budget       payments - grid bill (0 under budget balance); for the pricing steps the bill is rebuilt
                         from the net demand outside the model, so a balanced budget cannot rest on an inflated bill
    n_IR_R, n_IR_I       members not worse off than under R / under I (R is the IR benchmark of the models, D18)
    shortfall_vs_R       what the worse-off members lack to be as well off as under R
    blocking_members     the members with a shortfall
These four use each member's final cost: in the fee step, its cost after its fee. (The fee variant's own summary
counts n_IR_R and the blocking members before the fees.) Where DP^BB beats R the fee step's aggregate condition does
not bind, so the fee step has DP^BB's welfare; started from DP^BB's solution it returns that solution, and the fees
give DP^BB's shortfall back to DP^BB's blocking members.
    energy_above_cap, peak_import, load_deviation_kWh   the DSO's view and the flexibility used
    max_price_diff_vs_C  largest gap between the posted price and C's internal price (DKK/kWh)
    status, mip_gap      how the solve ended (OPTIMAL, TIME_LIMIT, INFEASIBLE, NO_SOLUTION_IN_TIME in pricing.py)
    max_complementarity_residual, max_strong_duality_residual   exactness of the KKT reformulation (zero when exact)
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from src.compare import asset_class
from src.experiments import SWEEPS
from src.models.config import CONFIGS, IR_TOL, DispatchConfig
from src.models.dispatch import DispatchResult, solve
from src.models.pricing import OPTIMAL, TIME_LIMIT_S, ModelNotSolved, solve_pricing

# (name in the report, variant key in PRICING_CONFIGS), in the order the requirements are added
STEPS = (("DP", "DP"), ("DP^BB", "DP_BB"), ("DP^BB,IR", "DP_BB_IR"), ("DP^BB,IR-fee", "DP_BB_IR_fee"))
PREVIOUS_STEP = {"DP": "C", "DP^BB": "DP", "DP^BB,IR": "DP^BB", "DP^BB,IR-fee": "DP^BB"}
CAP_FACTORS = (0.9, 1.1, 1.3, 1.6, 2.0, 2.5, 3.0)
SWEEP_TIME_LIMIT_S = 300   # per MILP in the sweep, so that the whole study takes about 25 min


@dataclass
class PricingComparison:
    results: dict[str, DispatchResult]   # the models that were solved
    status: dict[str, str]               # every model: how its solve ended (status words in pricing.py)
    summary: pd.DataFrame                # one row per model
    members: pd.DataFrame                # one row per member

    def save(self, folder: Path | str) -> list[Path]:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        paths = [folder / "summary.csv", folder / "members.csv"]
        self.summary.to_csv(paths[0])
        self.members.to_csv(paths[1])
        return paths


@dataclass
class PricingCapSweep:
    table: pd.DataFrame                  # one row per cap factor and model

    def save(self, folder: Path | str) -> list[Path]:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "cap.csv"
        self.table.to_csv(path, index=False)
        return [path]


# ---------------------------------------------------------------------------------------------------- solving
def _solve_q1_models(community, contract: DispatchConfig) -> dict[str, DispatchResult]:
    """R, I and C at the given contract terms. R has no contract, so the cap does not change its schedule or cost; it is
    scaled only so that R's energy above the cap is measured against the same cap as the other models."""
    individual = replace(CONFIGS["I"], beta=contract.beta, alpha=contract.alpha, cap_scale=contract.cap_scale)
    return {
        "R": solve(community, replace(CONFIGS["R"], cap_scale=contract.cap_scale)),
        "I": solve(community, individual),
        "C": solve(community, contract),
    }


def _solve_steps(community, contract: DispatchConfig, results: dict, status: dict, time_limit_s: float) -> None:
    """Solve the pricing steps in order. The IR steps start from the DP^BB solution, or from C's when DP^BB has none,
    so that every step is attempted at every cap."""
    for name, key in STEPS:
        start = results.get("DP^BB", results["C"]) if key in ("DP_BB_IR", "DP_BB_IR_fee") else None
        try:
            results[name] = solve_pricing(community, key, contract, start, time_limit_s)
            status[name] = results[name].summary["status"]
        except ModelNotSolved as err:
            status[name] = err.status


def run_pricing_comparison(community) -> PricingComparison:
    """The base case: R, I and C from Question 1, then the pricing steps."""
    results = _solve_q1_models(community, CONFIGS["C"])
    status = {name: OPTIMAL for name in results}
    _solve_steps(community, CONFIGS["C"], results, status, TIME_LIMIT_S)
    summary = pd.DataFrame([_model_row(name, results, status) for name in status]).set_index("model")
    return PricingComparison(results, status, summary, _member_costs(results))


def run_pricing_cap_sweep(community) -> PricingCapSweep:
    """The same models at every cap factor f (cap = f x E^R / 24), one contract term changed at a time."""
    spec, f_base = SWEEPS["cap"], community.contract.capacity_limit_daily_energy_factor
    rows = []
    for factor in CAP_FACTORS:
        contract = spec.to_config(CONFIGS["C"], factor, f_base)
        results = _solve_q1_models(community, contract)
        status = {name: OPTIMAL for name in results}
        _solve_steps(community, contract, results, status, SWEEP_TIME_LIMIT_S)
        for name in status:
            rows.append({"cap_factor": factor, **_model_row(name, results, status)})
        print(f"f = {factor}: " + ", ".join(f"{name} {status[name]}" for name in status))
    return PricingCapSweep(pd.DataFrame(rows))


# ---------------------------------------------------------------------------------------------------- metrics
def _model_row(name: str, results: dict, status: dict) -> dict:
    """The metrics of one model (empty apart from its status when it has no solution)."""
    row = {"model": name, "status": status[name]}
    result = results.get(name)
    if result is None:
        return row
    s, members = result.summary, result.members
    cost_R, cost_I, cost_C = (results[m].summary["total_cost"] for m in ("R", "I", "C"))
    member_cost_R, member_cost_I = results["R"].members["total_cost"], results["I"].members["total_cost"]
    # A member's final cost: after its fee in the fee step, otherwise its own cost (settled cost behind the meter)
    final_cost = members["cost_after_fee"] if "cost_after_fee" in members else members["total_cost"]
    shortfall = (final_cost - member_cost_R).clip(lower=0.0)
    blocking = shortfall[shortfall > IR_TOL]
    previous = PREVIOUS_STEP.get(name)

    row["total_cost"] = s["total_cost"]
    row["cost_vs_C"] = s["total_cost"] - cost_C
    row["step_cost"] = s["total_cost"] - results[previous].summary["total_cost"] if previous in results else np.nan
    # Only meaningful when C saves money over R; otherwise compare the costs directly (cost_vs_C and total_cost)
    c_saving = cost_R - cost_C
    row["value_recovered_pct"] = 100 * (cost_R - s["total_cost"]) / c_saving if c_saving > IR_TOL else np.nan
    row["manager_budget"] = s.get("manager_budget_from_net_demand", s.get("manager_budget", np.nan))
    row["n_IR_R"] = int((final_cost <= member_cost_R + IR_TOL).sum()) if name != "R" else np.nan
    row["n_IR_I"] = int((final_cost <= member_cost_I + IR_TOL).sum()) if name not in ("R", "I") else np.nan
    row["shortfall_vs_R"] = float(blocking.sum())
    row["blocking_members"] = ";".join(blocking.index)
    row["energy_above_cap"] = s["energy_above_cap"]
    row["peak_import"] = s["peak_import"]
    row["load_deviation_kWh"] = s["load_deviation_kWh"]
    row["max_price_diff_vs_C"] = s.get("max_price_diff_vs_C", np.nan)
    row["mip_gap"] = s.get("mip_gap", np.nan)
    row["max_complementarity_residual"] = s.get("max_complementarity_residual", np.nan)
    row["max_strong_duality_residual"] = s.get("max_strong_duality_residual", np.nan)
    return row


def _member_costs(results: dict) -> pd.DataFrame:
    """One row per member: its daily cost (DKK) under every solved model, and its fee in the fee step."""
    C = results["C"].members
    table = pd.DataFrame({
        "archetype": C["archetype"],                            # slope class and assets, e.g. "L3+PV"
        "slope": C["slope"],                                    # discomfort cost per kWh of deviation
        "asset_class": C["archetype"].map(asset_class),         # none, PV, battery, PV + battery
    })
    for name, result in results.items():
        table[f"cost_{name}"] = result.members["total_cost"]    # under C and DP: local cost + payment
    if "DP^BB,IR-fee" in results:
        table["fee"] = results["DP^BB,IR-fee"].members["fee"]  # > 0: the member pays extra; < 0: rebate
        table["cost_after_fee"] = results["DP^BB,IR-fee"].members["cost_after_fee"]
    table.index.name = "member"
    return table


# ---------------------------------------------------------------------------------------------------- printing
def print_pricing_comparison(res: PricingComparison) -> None:
    pd.set_option("display.width", 200)
    columns = ["status", "total_cost", "cost_vs_C", "step_cost", "value_recovered_pct", "manager_budget", "n_IR_R",
               "n_IR_I", "shortfall_vs_R", "energy_above_cap", "peak_import"]
    print("\n========== Q2: THE PRICING STEPS AGAINST R, I AND C (costs in DKK) ==========")
    print(res.summary[columns].round(2).to_string())
    print("\nBlocking members (worse off than under R):")
    for name, row in res.summary.iterrows():
        if isinstance(row.get("blocking_members"), str) and row["blocking_members"]:
            print(f"  {name:<14} {row['blocking_members'].replace(';', ', ')}")
    print("\n---------- Member costs (DKK) ----------")
    print(res.members.drop(columns=["archetype", "asset_class"]).round(2).to_string())


def print_pricing_cap_sweep(res: PricingCapSweep) -> None:
    pd.set_option("display.width", 200)
    columns = ["cap_factor", "model", "status", "total_cost", "cost_vs_C", "n_IR_R", "n_IR_I", "shortfall_vs_R",
               "blocking_members"]
    print("\n========== Q2: THE PRICING STEPS ALONG THE CAP FACTOR f ==========")
    print(res.table[columns].round(2).to_string(index=False))
    print(f"\nLargest KKT residuals over the solved steps: complementarity "
          f"{res.table['max_complementarity_residual'].max():.1e}, strong duality "
          f"{res.table['max_strong_duality_residual'].max():.1e}")
