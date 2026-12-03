"""Question 3: a policy replayed on a set of scenarios.

A policy is one posted price vector p_t (DKK/kWh), the same in every scenario. In each scenario the members respond to
it. A member can have several equally cheap schedules, so two tie-breaks are reported.

Own choice (the primary result): after prices are posted nobody can coordinate the members, so each member chooses
alone, in its own linear program, in three stages:
    1. cost:            minimise local cost + DT * sum_t p_t * net_load_t                              -> c_best
    2. least change:    with cost <= c_best + OPTIMAL_COST_TOL, minimise in kWh, with equal weights, the
                        deviation from the reference load + battery charge and discharge + curtailed PV -> s_best
    3. unique net load: with that score also <= s_best + TIE_TOL, minimise sum_t net_load_t^2. This is strictly
                        convex in the net load, so the net load is unique.
Coordinated (the optimistic benchmark the pricing models assume): C's community model, in three stages:
    1. every member's c_best, as above
    2. maximise the community's welfare with every member at cost <= c_best + OPTIMAL_COST_TOL             -> W_best
    3. with welfare >= W_best - TIE_TOL, minimise the sum over members and hours of net_load^2
It is the best case for the community among the members' optimal responses; own choice is not the worst case.

Cost-window check: every member's cost, recomputed from its final schedule, must be within COST_CHECK_TOL of its
c_best. IR uses c_best (src/q3_scenarios.py), so it is the same under both tie-breaks.

TIE_TOL = 1e-6 is the slack, in kWh (stage-2 score) or DKK (welfare), when the optimum of a stage is held.
"""
from __future__ import annotations

import time

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from src.data_loader import CommunityData, InputData
from src.models.config import BUDGET_BALANCE_SLACK_DKK, DT, OPTIMAL_COST_TOL
from src.models.dispatch import CommunityDispatch, solve
from src.models.member import MemberModel
from src.q3_scenarios import BUDGET_TOL, COST_CHECK_TOL, price_id, scenario_community, scenario_metrics

TIE_TOL = 1e-6
OWN_CHOICE, COORDINATED = "own choice", "coordinated"


def _optimise(m: gp.Model, where: str) -> float:
    """Solve, and return the objective value. Every stage must solve to optimality."""
    m.optimize()
    if m.Status != GRB.OPTIMAL:
        raise RuntimeError(f"{where}: Gurobi status {m.Status}")
    return m.ObjVal


def _cost(member: MemberModel, price: np.ndarray) -> gp.LinExpr:
    """The member's cost at the posted prices (DKK): its local cost plus what it pays for its net load."""
    return member.local_cost + gp.quicksum(DT * float(price[t]) * member.net_load[t] for t in member.T)


def _change_score(member: MemberModel) -> gp.LinExpr:
    """kWh the member moves away from what it would do without prices, with equal weights: the deviation from its
    reference load, its battery charge plus discharge, and its curtailed PV."""
    d, v = member.data, member.var
    score = gp.quicksum(DT * (v["abs_deviation"][t] + float(d.pv_available[t]) - v["pv"][t]) for t in member.T)
    if d.has_battery:
        score += gp.quicksum(DT * (v["battery_chg"][t] + v["battery_dis"][t]) for t in member.T)
    return score


def _sum_of_squares(members) -> gp.QuadExpr:
    """The sum over the members and hours of net_load^2 (stage 3)."""
    return gp.quicksum(member.net_load[t] * member.net_load[t] for member in members for t in member.T)


def _best_cost(data: InputData, price: np.ndarray, where: str) -> tuple[gp.Model, MemberModel, float]:
    """Stage 1, in the member's own model: its lowest cost c_best at the prices. Returns the solved model too."""
    m = gp.Model(f"own_choice_{data.consumer_id}")
    m.setParam("OutputFlag", 0)
    member = MemberModel(m, data).build()
    m.setObjective(_cost(member, price), GRB.MINIMIZE)
    return m, member, _optimise(m, f"{where}, member {data.consumer_id}, stage 1 (cost)")


def best_costs(community_y: CommunityData, posted_price, where: str = "") -> dict[str, float]:
    """Every member's c_best at the posted prices (stage 1 only). SDP's training metrics use it too."""
    price = np.asarray(posted_price, dtype=float)
    return {data.consumer_id: _best_cost(data, price, where)[2] for data in community_y.members}


def _own_choice(community_y: CommunityData, price: np.ndarray, where: str):
    """Every member alone, in three stages. Returns each member's c_best, net load and local cost."""
    c_best, net_load, local_cost = {}, {}, {}
    for data in community_y.members:
        n = data.consumer_id
        m, member, c_best[n] = _best_cost(data, price, where)
        m.addLConstr(_cost(member, price) <= c_best[n] + OPTIMAL_COST_TOL, name="keep_optimal_cost")
        m.setObjective(_change_score(member), GRB.MINIMIZE)
        s_best = _optimise(m, f"{where}, member {n}, stage 2 (least change)")
        m.addLConstr(_change_score(member) <= s_best + TIE_TOL, name="keep_least_change")
        m.setObjective(_sum_of_squares([member]), GRB.MINIMIZE)
        _optimise(m, f"{where}, member {n}, stage 3 (unique net load)")
        net_load[n] = np.array([member.net_load[t].getValue() for t in member.T])
        local_cost[n] = member.local_cost.getValue()
    return c_best, net_load, local_cost


def _coordinated(community_y: CommunityData, price: np.ndarray, c_best: dict[str, float], where: str):
    """C's community model with every member kept at its optimal cost, in stages 2 and 3. Returns each member's net
    load and local cost."""
    dispatch = CommunityDispatch(community_y, "C").build()   # members, meter, cap and the welfare objective of C
    m = dispatch.m
    for n, member in dispatch.members.items():
        m.addLConstr(_cost(member, price) <= c_best[n] + OPTIMAL_COST_TOL, name=f"{n}_keep_optimal_cost")
    welfare = -dispatch.local_cost - dispatch.grid_bill
    w_best = _optimise(m, f"{where}, coordinated, stage 2 (welfare)")
    m.addLConstr(welfare >= w_best - TIE_TOL, name="keep_welfare")
    m.setObjective(_sum_of_squares(dispatch.members.values()), GRB.MINIMIZE)
    _optimise(m, f"{where}, coordinated, stage 3 (unique net loads)")
    net_load = {n: np.array([member.net_load[t].getValue() for t in member.T]) for n, member in dispatch.members.items()}
    local_cost = {n: member.local_cost.getValue() for n, member in dispatch.members.items()}
    return net_load, local_cost


def replay(community: CommunityData, posted_price, scenarios: list[dict], set_name: str,
           seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The policy's outcome in every scenario of a set, under both tie-breaks: one row per scenario and tie-break, and
    one row per member, scenario and tie-break (see src/q3_scenarios.py for the metrics)."""
    price = np.asarray(posted_price, dtype=float)
    pid = price_id(price)
    scenario_rows, member_rows = [], []
    start = time.perf_counter()
    for i, scenario in enumerate(scenarios):
        k = scenario["id"]
        where = f"{set_name} scenario {k}"
        sc = scenario_community(community, scenario)
        try:
            cost_R = solve(sc, "R").members["total_cost"]   # each member's cost without contract
        except RuntimeError as err:
            raise RuntimeError(f"{where}, model R: {err}") from err
        c_best, own_net_load, own_local_cost = _own_choice(sc, price, where)
        responses = {OWN_CHOICE: (own_net_load, own_local_cost),
                     COORDINATED: _coordinated(sc, price, c_best, where)}
        for tie_break, (net_load, local_cost) in responses.items():
            row, members = scenario_metrics(net_load, local_cost, c_best, price, sc, cost_R)
            labels = {"set": set_name, "scenario": k, "probability": scenario["probability"], "tie_break": tie_break}
            scenario_rows.append({**labels, "seed": seed, "n_scenarios": len(scenarios), "price_id": pid, **row,
                                  "cost_check_ok": row["max_cost_residual"] <= COST_CHECK_TOL})
            member_rows += [{**labels, **member} for member in members]
        print(f"  {set_name}: scenario {i + 1} of {len(scenarios)} replayed ({time.perf_counter() - start:.0f} s)")
    return pd.DataFrame(scenario_rows), pd.DataFrame(member_rows)


def quantile(values: np.ndarray, probabilities: np.ndarray, q: float) -> float:
    """Empirical (inverted CDF) quantile: the smallest value whose cumulative probability reaches q."""
    order = np.argsort(values, kind="stable")
    cumulative = np.cumsum(probabilities[order])
    index = min(int(np.searchsorted(cumulative, q - 1e-12)), len(values) - 1)
    return float(values[order][index])


def cvar(values: np.ndarray, probabilities: np.ndarray, alpha: float = 0.95) -> float:
    """The expected value of the costliest (1 - alpha) of the probability mass, with a fraction of the last scenario."""
    tail = 1.0 - alpha
    remaining, total = tail, 0.0
    for i in np.argsort(-values, kind="stable"):
        weight = min(probabilities[i], remaining)
        total += weight * values[i]
        remaining -= weight
        if remaining <= 1e-12:
            break
    return float(total / tail)


def summary_table(scenario_rows: pd.DataFrame, member_rows: pd.DataFrame, replay_time_s: float) -> pd.DataFrame:
    """One row per tie-break, every figure probability-weighted over all scenarios of the set."""
    rows = []
    for tie_break, s in scenario_rows.groupby("tie_break", sort=False):
        p = s["probability"].to_numpy(dtype=float)

        def expected(values) -> float:
            return float(np.dot(p, np.asarray(values, dtype=float)))

        cost = s["total_cost"].to_numpy(dtype=float)
        budget = s["manager_budget"].to_numpy(dtype=float)
        members = member_rows[member_rows["tie_break"] == tie_break]
        rows.append({
            "tie_break": tie_break,
            "set": s["set"].iloc[0],
            "seed": int(s["seed"].iloc[0]),
            "n_scenarios": int(s["n_scenarios"].iloc[0]),
            "price_id": s["price_id"].iloc[0],
            # Total cost (DKK)
            "expected_total_cost": expected(cost),
            "total_cost_p5": quantile(cost, p, 0.05),
            "total_cost_p25": quantile(cost, p, 0.25),
            "total_cost_p50": quantile(cost, p, 0.50),
            "total_cost_p75": quantile(cost, p, 0.75),
            "total_cost_p95": quantile(cost, p, 0.95),
            "total_cost_cvar95": cvar(cost, p),
            # Its components (DKK)
            "expected_local_cost": expected(s["local_cost"]),
            "expected_energy_cost": expected(s["energy_cost"]),
            "expected_tariff_cost": expected(s["tariff_cost"]),
            "expected_penalty_cost": expected(s["penalty_cost"]),
            "penalty_cost_p95": quantile(s["penalty_cost"].to_numpy(dtype=float), p, 0.95),
            # The manager's budget (DKK; below zero is a deficit, above the slack a surplus, the same for every policy)
            "expected_manager_budget": expected(budget),
            "manager_budget_p5": quantile(budget, p, 0.05),
            "deficit_frequency": expected(budget < -BUDGET_TOL),
            "expected_deficit": expected(np.maximum(-budget, 0.0)),
            "surplus_frequency": expected(budget > BUDGET_BALANCE_SLACK_DKK + BUDGET_TOL),
            # The cap
            "exceedance_frequency": expected(s["hours_above_cap"] > 0),
            "expected_energy_above_cap": expected(s["energy_above_cap"]),             # kWh
            # Individual rationality against R (the same for both tie-breaks)
            "expected_members_worse_off": float((members["probability"] * members["worse_off"]).sum()),
            "expected_ir_shortfall_total": expected(s["ir_shortfall_total"]),        # DKK
            # Checks
            "max_cost_residual": float(s["max_cost_residual"].max()),               # DKK
            "replay_time_s": replay_time_s,
        })
    return pd.DataFrame(rows).set_index("tie_break")


def _cell(value) -> str:
    if isinstance(value, (float, np.floating)):
        return f"{value:.2e}" if 0 < abs(value) < 1e-3 else f"{value:.4f}"
    return str(value)


def print_replay(summary: pd.DataFrame, member_rows: pd.DataFrame) -> None:
    """The summary, one column per tie-break, then every member's chance of being worse off than under R."""
    first = summary.iloc[0]
    print(f"\nReplay of the prices {first['price_id']} on the {first['set']} set "
          f"({first['n_scenarios']} scenarios, seed {first['seed']})")
    print(f"{'':30s}" + "".join(f"{tie_break:>16s}" for tie_break in summary.index))
    for column in summary.columns.drop(["set", "seed", "n_scenarios", "price_id"]):
        print(f"{column:30s}" + "".join(f"{_cell(value):>16s}" for value in summary[column]))

    own = member_rows[member_rows["tie_break"] == OWN_CHOICE]
    weighted = pd.DataFrame({"member": own["member"],
                             "p_worse_off": own["probability"] * own["worse_off"],
                             "expected_shortfall": own["probability"] * own["shortfall"]})
    per_member = weighted.groupby("member", sort=False).sum()
    print("\nIndividual rationality against R (the same under both tie-breaks)")
    print(f"{'member':10s}{'P(worse off)':>14s}{'E[shortfall] DKK':>18s}")
    for member, row in per_member.iterrows():
        print(f"{member:10s}{row['p_worse_off']:14.2f}{row['expected_shortfall']:18.4f}")
