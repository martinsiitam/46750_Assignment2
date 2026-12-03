"""Question 3: the scenarios of the members' uncertain preferences, and the metrics of one scenario.

Scenario. One draw of the members' reference profiles. Every member n gets its own profile scaling parameter theta_n,
drawn from a scaled Beta distribution on [0.8, 1.2] with mean 1 (preference_uncertainty_params.json), and its
reference profile becomes rho_t ^ theta_n (src/scenario_generation.py). theta = 1 is the expected preference: the
community as loaded. The scenarios of a set are equally likely, phi_y = 1/N.

The loader's rule. In every scenario a member is rebuilt as src/data_loader.py builds it from the scenario's load data:
    reference_load       = load_max_kWh * rho ^ theta                                         kWh/h
    min_daily_energy_kWh = the scenario's min_total_energy_per_day_kWh (= DT * sum of reference_load)   kWh
    load_lower_kWh       = max(load_min_kWh, reference_load - max_hourly_deviation_kWh)       kWh/h
    load_upper_kWh       = min(load_max_kWh, reference_load + max_hourly_deviation_kWh)       kWh/h
Nothing else changes: prices, PV, battery, discomfort slope and contract are those of the loaded day.

Seeds. The in-sample (training) sets use IN_SAMPLE_SEED, the out-of-sample set OUT_OF_SAMPLE_SEED. For one seed the
sets are nested: the first k scenarios of a set of N are the set of k. A set of 1 is the expected preference (theta = 1).

Metrics of one scenario, for posted prices p_t (DKK/kWh) and the members' net loads (kWh/h, > 0 = taken from the grid):
    net_demand_t = the sum of the net loads; import = max(net_demand, 0); export = max(-net_demand, 0);
    excess = max(import - cap, 0)
    energy_cost    = DT * sum_t day_ahead_t * net_demand_t                                    DKK
    tariff_cost    = DT * sum_t (tau_imp * (import_t - excess_t) + tau_exp * export_t)        DKK
    penalty_cost   = DT * sum_t alpha * excess_t                                              DKK
    grid_bill      = energy_cost + tariff_cost + penalty_cost: what the manager pays          DKK
    payments       = DT * sum_n sum_t p_t * net_load_nt: what the members pay the manager      DKK
    manager_budget = payments - grid_bill; below zero is a deficit                            DKK
    total_cost     = the members' local costs + grid_bill (minus the community's welfare)     DKK
    hours_above_cap: hours with import more than CAP_TOL_KW above the cap; energy_above_cap = DT * sum_t excess_t (kWh)
Per member:
    cost          = local cost + DT * sum_t p_t * net_load_t, from its schedule               DKK
    optimal_cost  = its lowest cost at the prices (c_best)                                    DKK
    cost_residual = |cost - optimal_cost|                                                     DKK
    shortfall     = max(optimal_cost - cost_R, 0), set to 0 when at most IR_TOL (as in Q2), where cost_R is its cost
                    without contract (model R) in the same scenario; worse_off = shortfall > 0
IR uses optimal_cost, never the schedule's cost, so the choice among equally cheap schedules cannot change it.

Tolerances (DKK): a budget below -BUDGET_TOL counts as a deficit (results are shown to 0.01 DKK, and solver noise must
not count). COST_CHECK_TOL is the largest gap allowed between a solution and its rebuilt values: a member's cost
against c_best, and the saved checks of a policy before its prices are replayed.
"""
from __future__ import annotations

import dataclasses
import hashlib
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd

from src.data_loader import CommunityData, InputData
from src.models.config import CAP_TOL_KW, CONFIGS, DT, IR_TOL
from src.models.pricing import OPTIMAL, TIME_LIMIT
from src.scenario_generation import day_data, draw_preference_scenarios, load_json

IN_SAMPLE_SEED = 1        # the training sets of SDP, and the in-sample replays
OUT_OF_SAMPLE_SEED = 2    # the unseen set that every policy is replayed on
N_IN_SAMPLE = 5           # the default size of the training set
N_OUT_OF_SAMPLE = 100
N_HOURS = 24
BUDGET_TOL = 0.01         # DKK
COST_CHECK_TOL = 1e-4     # DKK


def draw_scenarios(community: CommunityData, n: int, seed: int) -> list[dict]:
    """n equally likely scenarios of the members' reference profiles on the community's day."""
    if n < 1:   # the generator would silently return the expected preference (theta = 1)
        raise ValueError(f"the number of scenarios must be at least 1, not {n}")
    raw = community.raw
    # The catalogue of the day loaded: without it, every day would get the reference profiles of d1
    app_day, _ = day_data(raw["appliance_params"], raw["bus_params"], raw["weekly_profiles"], community.day)
    rules = load_json("preference_uncertainty_params.json")
    return draw_preference_scenarios(app_day, raw["params"], rules, n, seed, quantities=("profile",))


def scenario_members(community: CommunityData, scenario: dict, suffix: str = "") -> list[InputData]:
    """The members in one scenario, rebuilt with the loader's rule (see the module docstring). The suffix is added to
    every member's name, so that a model holding several scenarios has unique variable names."""
    members = []
    for member in community.members:
        load = scenario["members"][member.consumer_id][member.raw["load"]["load_id"]]
        reference = member.load_max_kWh * np.asarray(load["reference_load_capacity_factor"], dtype=float)
        if member.max_hourly_deviation_kWh is None:   # no hourly limit around the reference: the full range
            lower, upper = member.load_lower_kWh, member.load_upper_kWh
        else:
            lower = np.maximum(member.load_min_kWh, reference - member.max_hourly_deviation_kWh)
            upper = np.minimum(member.load_max_kWh, reference + member.max_hourly_deviation_kWh)
        minimum = load.get("min_total_energy_per_day_kWh")
        members.append(dataclasses.replace(
            member, consumer_id=member.consumer_id + suffix, reference_load=reference,
            min_daily_energy_kWh=None if minimum is None else float(minimum),
            load_lower_kWh=lower, load_upper_kWh=upper))
    return members


def scenario_community(community: CommunityData, scenario: dict) -> CommunityData:
    """The community in one scenario: the same day and contract, with the scenario's members."""
    return dataclasses.replace(community, members=scenario_members(community, scenario))


def contract_terms(community: CommunityData) -> dict:
    """C's contract terms, as CommunityDispatch builds them: discount, penalty, discounted tariffs and the cap (kW)."""
    config, contract = CONFIGS["C"], community.contract
    beta = config.resolved_beta(contract)
    return {
        "beta": beta,
        "alpha": config.resolved_alpha(contract),
        "tau_imp": (1 - beta) * community.import_tariff,
        "tau_exp": (1 - beta) * community.export_tariff,
        "cap": np.asarray(contract.capacity_limit_kW, dtype=float) * config.cap_scale,
    }


def manifest(community: CommunityData, scenarios: list[dict], seed: int) -> pd.DataFrame:
    """The scenarios of a set as used: one row per scenario and member, with the member's reference profile."""
    rows = []
    for scenario in scenarios:
        for member in scenario_members(community, scenario):
            n = member.consumer_id
            row = {
                "scenario": scenario["id"],
                "probability": scenario["probability"],
                "seed": seed,
                "numpy_version": np.__version__,   # the Beta draws may differ between NumPy versions
                "member": n,
                "draw_index": scenario["index"][("profile", n)],
                "theta": scenario["theta"]["profile"][n],
                "daily_reference_kWh": float(DT * member.reference_load.sum()),
            }
            row.update({f"reference_{t}": float(value) for t, value in enumerate(member.reference_load)})
            rows.append(row)
    return pd.DataFrame(rows)


def price_id(posted_price) -> str:
    """A short fingerprint of a price vector: the first 12 characters of the SHA-256 hash of the prices rounded to 10
    decimals. A replay records it, so that a replay of older prices can be recognised."""
    prices = np.round(np.asarray(posted_price, dtype=float), 10) + 0.0   # + 0.0 turns -0.0 into 0.0
    return hashlib.sha256(prices.tobytes()).hexdigest()[:12]


def read_posted_prices(hourly_csv: Path) -> np.ndarray:
    """The 24 posted prices (DKK/kWh) of a saved policy, in hour order 0-23. Raises ValueError if the file does not
    hold every hour exactly once with a finite internal_price."""
    hourly = pd.read_csv(hourly_csv, index_col="hour")
    if "internal_price" not in hourly:
        raise ValueError(f"{hourly_csv} has no internal_price column")
    hours = hourly.index.tolist()
    if sorted(hours) != list(range(N_HOURS)):
        raise ValueError(f"{hourly_csv} must hold the hours 0-{N_HOURS - 1}, each once; it holds {hours}")
    # Reindexed, so that rows in another order cannot put a price in the wrong hour
    prices = hourly["internal_price"].reindex(range(N_HOURS)).to_numpy(dtype=float)
    if not np.isfinite(prices).all():
        raise ValueError(f"{hourly_csv}: internal_price is not finite in every hour")
    return prices


def policy_problems(summary_csv: Path, deterministic: bool, settings: dict | None = None,
                    n_scenarios: int | None = None) -> list[str]:
    """Why a saved policy's prices may not be replayed; an empty list when they may.

    A status with a solution is not enough, and the prices in hourly.csv next to the summary must be the ones it
    validated.
    - An SDP-family summary must show that its training checks passed (training_checks_ok), hold the requested
      settings (epsilon, cvar_weight, budget_slack_dkk, band_upper_dkk, as StochasticConfig.settings gives them; a
      summary written before the budget slack existed counts as slack 0, and an SDP^CC summary without band_upper_dkk,
      from the earlier deficit-only rule, is refused) and, when n_scenarios is given, the training set of that size
      and IN_SAMPLE_SEED. At N = 1 it must have passed its check against DP^det (baseline_check). The price_id of
      hourly.csv must equal the summary's.
    - DP^det's summary (written by Q2's code) has no such verdict and no price_id, so its saved budget, grid-bill and
      KKT checks are compared with COST_CHECK_TOL here, and its hourly.csv must reproduce the saved payments: in every
      hour payments = internal_price * DT * (import - export), and their sum the summary's payments."""
    if not Path(summary_csv).exists():
        return [f"{summary_csv} does not exist"]
    summary = pd.read_csv(summary_csv, index_col=0)["value"]
    hourly_csv = Path(summary_csv).with_name("hourly.csv")
    status = summary.get("status")
    if status not in (OPTIMAL, TIME_LIMIT):
        return [f"status {status!r}: the run has no solution"]
    if not deterministic:
        problems = []
        for field, wanted in (settings or {}).items():
            saved = summary.get(field, "0" if field == "budget_slack_dkk" else None)
            saved = None if pd.isna(saved) else Fraction(str(saved))
            if saved != (None if wanted is None else Fraction(wanted)):
                problems.append(f"{field} is {saved} in the summary, not {wanted}")
        n_saved, seed_saved = int(summary.get("n_scenarios")), int(summary.get("in_sample_seed"))
        if n_scenarios is not None and (n_saved, seed_saved) != (n_scenarios, IN_SAMPLE_SEED):
            problems.append(f"the summary was trained on {n_saved} scenarios of seed {seed_saved}, not {n_scenarios} "
                            f"of seed {IN_SAMPLE_SEED}")
        if str(summary.get("training_checks_ok")) != "True":
            problems.append(f"training checks failed: {summary.get('training_checks_failed')}")
        if n_saved == 1 and summary.get("baseline_check") != "passed":
            problems.append(f"baseline check against DP^det: {summary.get('baseline_check')}, not passed")
        try:
            saved_id = price_id(read_posted_prices(hourly_csv))
            if saved_id != summary.get("price_id"):
                problems.append(f"the prices in hourly.csv (price_id {saved_id}) are not the ones the summary "
                                f"validated (price_id {summary.get('price_id')})")
        except (OSError, ValueError) as err:
            problems.append(str(err))
        return problems
    try:
        hourly = pd.read_csv(hourly_csv, index_col="hour")
        payments = hourly["internal_price"] * DT * (hourly["import"] - hourly["export"])
        checks = {
            "|manager_budget|": abs(float(summary["manager_budget"])),
            "|manager_budget_from_net_demand|": abs(float(summary["manager_budget_from_net_demand"])),
            "|grid_bill - grid_bill_from_net_demand|": abs(float(summary["grid_bill"])
                                                           - float(summary["grid_bill_from_net_demand"])),
            "max_complementarity_residual": float(summary["max_complementarity_residual"]),
            "max_strong_duality_residual": float(summary["max_strong_duality_residual"]),
            # The prices in hourly.csv are the validated ones
            "max |hourly payments - price * net import|": float((hourly["payments"] - payments).abs().max()),
            "|sum of hourly payments - payments|": abs(float(hourly["payments"].sum()) - float(summary["payments"])),
        }
    except KeyError as err:
        return [f"{summary_csv} or its hourly.csv has no {err.args[0]}"]
    except (OSError, ValueError) as err:
        return [str(err)]
    # "not value <= tol" also catches a missing value (NaN)
    return [f"{name} = {value:.2e} is above {COST_CHECK_TOL:g} DKK" for name, value in checks.items()
            if not value <= COST_CHECK_TOL]


def scenario_metrics(net_load: dict[str, np.ndarray], local_cost: dict[str, float], optimal_cost: dict[str, float],
                     posted_price, community_y: CommunityData, cost_R) -> tuple[dict, list[dict]]:
    """The metrics of one scenario (see the module docstring): one community row and one row per member.

    net_load, local_cost and optimal_cost are keyed by member; cost_R is each member's cost under R in the same
    scenario. community_y is the scenario's community, for the day-ahead price and the contract terms."""
    terms = contract_terms(community_y)
    price = np.asarray(posted_price, dtype=float)
    day_ahead = np.asarray(community_y.energy_price, dtype=float)

    # The grid side, from the community's net demand alone
    net_demand = np.sum([net_load[n] for n in net_load], axis=0)
    imports = np.maximum(net_demand, 0.0)
    exports = np.maximum(-net_demand, 0.0)
    excess = np.maximum(imports - terms["cap"], 0.0)
    energy_cost = float(DT * (day_ahead * net_demand).sum())
    tariff_cost = float(DT * (terms["tau_imp"] * (imports - excess) + terms["tau_exp"] * exports).sum())
    penalty_cost = float(DT * (terms["alpha"] * excess).sum())
    grid_bill = energy_cost + tariff_cost + penalty_cost

    # Every member: what it pays, its cost against its optimal cost, and IR against R
    members = []
    for n in net_load:
        payment = float(DT * (price * net_load[n]).sum())
        cost = float(local_cost[n]) + payment
        shortfall = max(float(optimal_cost[n]) - float(cost_R[n]), 0.0)
        shortfall = shortfall if shortfall > IR_TOL else 0.0   # Q2's rule
        members.append({
            "member": n,
            "local_cost": float(local_cost[n]),
            "payment": payment,
            "cost": cost,
            "optimal_cost": float(optimal_cost[n]),
            "cost_residual": abs(cost - float(optimal_cost[n])),
            "cost_R": float(cost_R[n]),
            "shortfall": shortfall,
            "worse_off": shortfall > 0.0,
        })

    local = sum(row["local_cost"] for row in members)
    payments = sum(row["payment"] for row in members)
    community = {
        "total_cost": local + grid_bill,
        "local_cost": local,
        "grid_bill": grid_bill,
        "energy_cost": energy_cost,
        "tariff_cost": tariff_cost,
        "penalty_cost": penalty_cost,
        "payments": payments,
        "manager_budget": payments - grid_bill,
        "peak_import": float(imports.max()),
        "hours_above_cap": int((imports - terms["cap"] > CAP_TOL_KW).sum()),
        "energy_above_cap": float(DT * excess.sum()),
        "n_IR_R": int(sum(not row["worse_off"] for row in members)),
        "ir_shortfall_total": float(sum(row["shortfall"] for row in members)),
        "max_cost_residual": max(row["cost_residual"] for row in members),
    }
    return community, members
