"""Question 3: SDP, the base stochastic dynamic-pricing model (report 3.3).

The manager posts one price per hour before the members' preferences are known. The training set holds N equally
likely scenarios y of the members' reference profiles (src/q3_scenarios.py), each with probability phi_y. In every
scenario each member responds optimally to the same prices, so for every scenario the model holds
    the members' appliance models and KKT conditions (src/models/member.py, src/models/member_kkt.py), and
    the connection point: one meter with the cap, its energy balance and the exact grid bill (two SOS1 rules per hour,
    as in Q2: import or export, and excess only when the cap is used up).
The manager chooses the prices to
    maximise   - sum_y phi_y * (local_cost_y + grid_bill_y)          the expected welfare
    subject to   sum_y phi_y * (payments_y - grid_bill_y) = 0        budget balance in expectation
The prices are the first-stage decision; the members' schedules, the meter and the bill are the second stage, with one
copy per scenario. This makes a two-stage stochastic MILP. With one scenario at theta = 1 it is DP^det.

Size: every member-hour of every scenario adds a fixed number of variables, constraints and SOS1 pairs, so the model
grows as |N| * |Y| * |T|, plus |Y| * |T| for the meters, |T| prices and one budget constraint.

When a member has several best responses, the solver picks one (optimistic, as in Q2), so the training schedule is
"solver-selected". The replay (src/q3_replay.py) shows what happens when the members choose for themselves.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from src.data_loader import CommunityData
from src.models.config import DT
from src.models.dispatch import _Meter, solve
from src.models.member import MemberModel
from src.models.member_kkt import MemberKKT
from src.models.pricing import (INFEASIBLE, MIP_GAP, NO_SOLUTION_IN_TIME, OPTIMAL, THREADS, TIME_LIMIT, TIME_LIMIT_S,
                                ModelNotSolved)
from src.q3_replay import best_costs
from src.q3_scenarios import (COST_CHECK_TOL, IN_SAMPLE_SEED, contract_terms, price_id, scenario_community,
                              scenario_members, scenario_metrics)


@dataclass(frozen=True)
class StochasticConfig:
    """The settings of the stochastic pricing model. This milestone has the base model only; the variants of Step C
    add their own fields."""
    name: str = "SDP"
    bound_battery_duals: bool = False   # see MemberKKT._battery_conditions; a fallback only (Q3_Plan.md, B4)


@dataclass
class StochasticResult:
    """A solved SDP: the summary, the prices, and one row per training scenario and per member and scenario."""
    summary: dict
    hourly: pd.DataFrame
    scenarios: pd.DataFrame
    members: pd.DataFrame

    def save(self, folder: Path | str) -> list[Path]:
        """Write hourly.csv, scenarios.csv and members.csv, then summary.csv last: a summary marks a complete run."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        paths = [folder / "hourly.csv", folder / "scenarios.csv", folder / "members.csv", folder / "summary.csv"]
        self.hourly.to_csv(paths[0])
        self.scenarios.to_csv(paths[1], index=False)
        self.members.to_csv(paths[2], index=False)
        pd.Series(self.summary, name="value").to_csv(paths[3], header=True)
        return paths


class StochasticPricing:
    """Builds and solves SDP on a set of scenarios. build() solves nothing, so the model size can be checked first."""

    def __init__(self, community: CommunityData, scenarios: list[dict], config: StochasticConfig = StochasticConfig(),
                 start_prices: np.ndarray | None = None, time_limit_s: float = TIME_LIMIT_S, mip_focus: int = 0):
        self.community = community
        self.scenarios = scenarios
        self.config = config
        self.start_prices = start_prices    # DP^det's prices: a partial start (the prices only)
        self.time_limit_s = time_limit_s
        self.mip_focus = mip_focus
        self.members: list[dict[str, MemberModel]] = []   # per scenario: member (without suffix) -> its model
        self.kkt: list[MemberKKT] = []
        self.local_cost, self.grid_bill, self.payments = [], [], []   # per scenario (DKK)

    def build(self) -> "StochasticPricing":
        start = time.perf_counter()
        terms = contract_terms(self.community)
        self.tau_imp, self.tau_exp, self.alpha, self.cap = terms["tau_imp"], terms["tau_exp"], terms["alpha"], terms["cap"]
        self.T = range(self.community.members[0].n_hours)
        self.day_ahead = np.asarray(self.community.energy_price, dtype=float)
        # The range of C's internal prices, as in Q2: what exported energy is worth up to the dearest (penalised) import
        self.price_min = self.day_ahead - self.tau_exp
        self.price_max = self.day_ahead + self.alpha

        self.m = gp.Model(self.config.name)
        self.m.setParam("OutputFlag", 0)
        self.price = self.m.addVars(self.T, lb=self.price_min.tolist(), ub=self.price_max.tolist(), name="price")
        for k, scenario in enumerate(self.scenarios):
            self._add_scenario(k, scenario)
        self._set_objective()
        self._add_budget_balance()

        self.m.setParam("MIPGap", MIP_GAP)
        self.m.setParam("Threads", THREADS)
        self.m.setParam("TimeLimit", self.time_limit_s)
        self.m.setParam("MIPFocus", self.mip_focus)
        if self.start_prices is not None:
            for t in self.T:
                self.price[t].Start = float(np.clip(self.start_prices[t], self.price_min[t], self.price_max[t]))
        self.m.update()
        self.build_time_s = time.perf_counter() - start
        return self

    def _add_scenario(self, k: int, scenario: dict) -> None:
        """One scenario's second stage: its members with their KKT conditions, its meter, balance and exact bill."""
        m, T = self.m, self.T
        members, kkts = {}, []
        scenario_data = scenario_members(self.community, scenario, suffix=f"_y{k}")   # unique variable names
        for original, data in zip(self.community.members, scenario_data):
            member = MemberModel(m, data).build()
            members[original.consumer_id] = member
            kkts.append(MemberKKT(m, member, self.price, self.price_min, self.price_max,
                                  self.config.bound_battery_duals).build())
        meter = _Meter(m, f"community_y{k}", T, self.cap)
        m.addConstrs((DT * (gp.quicksum(member.net_load[t] for member in members.values()) - meter.imp[t] + meter.exp[t])
                      == 0 for t in T), name=f"community_y{k}_balance")
        self._add_exact_grid_bill(meter, k)

        self.members.append(members)
        self.kkt += kkts
        self.local_cost.append(gp.quicksum(member.local_cost for member in members.values()))
        self.grid_bill.append(gp.quicksum(
            DT * (float(self.day_ahead[t]) * (meter.imp[t] - meter.exp[t])
                  + meter.tariff_cost(t, self.tau_imp, self.tau_exp, self.alpha)) for t in T))
        self.payments.append(gp.quicksum(kkt.payment for kkt in kkts))

    def _add_exact_grid_bill(self, meter: _Meter, k: int) -> None:
        """The bill at the connection point is the bill the DSO sends (copied from DynamicPricing._add_exact_grid_bill):
        import and export are not both positive, and the excess is positive only when the cap is fully used."""
        for t in self.T:
            self.m.addSOS(GRB.SOS_TYPE1, [meter.imp[t], meter.exp[t]])
            unused_cap = self.m.addVar(lb=0.0, ub=float(meter.cap[t]), name=f"community_y{k}_unused_cap[{t}]")
            self.m.addLConstr(unused_cap == float(meter.cap[t]) - meter.below[t], name=f"community_y{k}_unused_cap_def[{t}]")
            self.m.addSOS(GRB.SOS_TYPE1, [meter.excess[t], unused_cap])

    def _set_objective(self) -> None:
        """The expected welfare: minus the probability-weighted local costs and grid bills."""
        phi = [scenario["probability"] for scenario in self.scenarios]
        self.m.setObjective(-gp.quicksum(p * (local + bill) for p, local, bill in zip(phi, self.local_cost, self.grid_bill)),
                            GRB.MAXIMIZE)

    def _add_budget_balance(self) -> None:
        """The members' payments cover the grid bill in expectation (not in every scenario)."""
        phi = [scenario["probability"] for scenario in self.scenarios]
        self.m.addLConstr(gp.quicksum(p * (pay - bill) for p, pay, bill in zip(phi, self.payments, self.grid_bill)) == 0,
                          name="budget_balance_in_expectation")

    def solve(self) -> StochasticResult:
        self.m.optimize()
        if self.m.SolCount == 0:
            statuses = {GRB.INFEASIBLE: INFEASIBLE, GRB.INF_OR_UNBD: INFEASIBLE, GRB.TIME_LIMIT: NO_SOLUTION_IN_TIME}
            raise ModelNotSolved(self.config.name, statuses.get(self.m.Status, f"Gurobi status {self.m.Status}"))
        status = OPTIMAL if self.m.Status == GRB.OPTIMAL else TIME_LIMIT
        if status != OPTIMAL:
            print(f"[WARN] {self.config.name}: time limit reached; best solution kept, MIP gap {self.m.MIPGap:.2e}")
        return self._extract(status)

    def _extract(self, status: str) -> StochasticResult:
        """The training metrics of every scenario, rebuilt from the schedules (src/q3_scenarios.py), and the checks."""
        prices = np.array([self.price[t].X for t in self.T])
        pid = price_id(prices)
        start = time.perf_counter()
        scenario_rows, member_rows = [], []
        for k, scenario in enumerate(self.scenarios):
            sc = scenario_community(self.community, scenario)
            cost_R = solve(sc, "R").members["total_cost"]
            c_best = best_costs(sc, prices, where=f"training scenario {scenario['id']}")
            members = self.members[k]
            net_load = {n: np.array([member.net_load[t].getValue() for t in self.T]) for n, member in members.items()}
            local_cost = {n: member.local_cost.getValue() for n, member in members.items()}
            row, rows = scenario_metrics(net_load, local_cost, c_best, prices, sc, cost_R)
            model_bill = self.grid_bill[k].getValue()
            labels = {"stage": "training", "tie_break": "solver-selected", "set": "in_sample",
                      "scenario": scenario["id"], "probability": scenario["probability"]}
            scenario_rows.append({**labels, "seed": IN_SAMPLE_SEED, "n_scenarios": len(self.scenarios),
                                  "price_id": pid, **row, "model_grid_bill": model_bill,
                                  "grid_bill_gap": abs(model_bill - row["grid_bill"])})
            member_rows += [{**labels, **member_row} for member_row in rows]
        benchmark_time_s = time.perf_counter() - start
        scenarios, members = pd.DataFrame(scenario_rows), pd.DataFrame(member_rows)

        phi = scenarios["probability"].to_numpy(dtype=float)
        total_cost = float(phi @ scenarios["total_cost"].to_numpy(dtype=float))
        manager_budget = float(phi @ scenarios["manager_budget"].to_numpy(dtype=float))
        objective, bound = float(self.m.ObjVal), float(self.m.ObjBound)
        checks = {
            "max_cost_residual": float(scenarios["max_cost_residual"].max()),   # members respond optimally
            "budget_check": manager_budget,                                    # rebuilt expected budget against 0
            "objective_check": -objective - total_cost,                        # solver objective against rebuilt cost
            "max_grid_bill_gap": float(scenarios["grid_bill_gap"].max()),     # model bill against rebuilt bill
            "max_complementarity_residual": max(kkt.complementarity_residual() for kkt in self.kkt),
            "max_strong_duality_residual": max(kkt.strong_duality_residual() for kkt in self.kkt),
        }
        failed = [name for name, value in checks.items() if not abs(value) <= COST_CHECK_TOL]
        restricted = self.config.bound_battery_duals   # then the bound belongs to the restricted model only
        summary = {
            # The run
            "model": self.config.name,
            "bound_battery_duals": restricted,
            "n_scenarios": len(self.scenarios),
            "in_sample_seed": IN_SAMPLE_SEED,
            "status": status,
            "time_limit_s": self.time_limit_s,
            "mip_focus": self.mip_focus,
            "mip_gap_limit": MIP_GAP,
            "threads": THREADS,
            "gurobi_version": ".".join(str(part) for part in gp.gurobi.version()),
            "price_id": pid,
            # The solver's objective: the expected welfare (DKK)
            "objective": objective,
            "objective_bound": bound,
            "mip_gap": float(self.m.MIPGap),
            "cost_lower_bound": None if restricted else -bound,          # the expected cost is at least this
            "restricted_cost_lower_bound": -bound if restricted else None,
            # Operating results, probability-weighted over the training scenarios
            "total_cost": total_cost,
            "manager_budget": manager_budget,
            "worst_manager_budget": float(scenarios["manager_budget"].min()),
            "energy_above_cap": float(phi @ scenarios["energy_above_cap"].to_numpy(dtype=float)),   # kWh
            # The training checks, each at most COST_CHECK_TOL in absolute value
            **checks,
            "training_checks_ok": not failed,
            "training_checks_failed": ";".join(failed),
            # Size and times
            "n_vars": self.m.NumVars,
            "n_constrs": self.m.NumConstrs,
            "n_sos": self.m.NumSOS,
            "build_time_s": self.build_time_s,
            "solve_time_s": self.m.Runtime,
            "benchmark_time_s": benchmark_time_s,
        }
        hourly = pd.DataFrame({"price": self.day_ahead, "internal_price": prices, "cap": self.cap},
                              index=pd.Index(list(self.T), name="hour"))
        return StochasticResult(summary, hourly, scenarios, members)


def save_sdp_no_solution(folder: Path, status: str, n_scenarios: int, time_limit_s: float, mip_focus: int,
                         elapsed_s: float) -> list[Path]:
    """Record a run without a solution: a summary.csv with the outcome only, which the replay refuses."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "summary.csv"
    outcome = {"model": StochasticConfig().name, "status": status, "n_scenarios": n_scenarios,
               "in_sample_seed": IN_SAMPLE_SEED, "time_limit_s": time_limit_s, "mip_focus": mip_focus,
               "elapsed_s": elapsed_s}
    pd.Series(outcome, name="value").to_csv(path, header=True)
    return [path]


def print_stochastic(result: StochasticResult) -> None:
    """The summary, then one line per training scenario."""
    s = result.summary
    print(f"\n{s['model']} on {s['n_scenarios']} training scenarios (seed {s['in_sample_seed']}): {s['status']}, "
          f"MIP gap {s['mip_gap']:.2e}, solve {s['solve_time_s']:.1f} s (build {s['build_time_s']:.1f} s, "
          f"benchmarks {s['benchmark_time_s']:.1f} s)")
    print(f"  expected total cost {s['total_cost']:.4f} DKK (lower bound "
          f"{s['cost_lower_bound'] if s['cost_lower_bound'] is None else round(s['cost_lower_bound'], 4)})")
    print(f"  expected budget {s['manager_budget']:.2e} DKK (worst scenario {s['worst_manager_budget']:.4f} DKK), "
          f"expected energy above the cap {s['energy_above_cap']:.4f} kWh")
    print(f"  size: {s['n_vars']} variables, {s['n_constrs']} constraints, {s['n_sos']} SOS1 pairs")
    verdict = "all passed" if s["training_checks_ok"] else f"FAILED: {s['training_checks_failed']}"
    print(f"  training checks (each at most {COST_CHECK_TOL:g} DKK): {verdict}")
    for name in ("max_cost_residual", "budget_check", "objective_check", "max_grid_bill_gap",
                 "max_complementarity_residual", "max_strong_duality_residual"):
        print(f"    {name:30s}{s[name]: .2e}")
    columns = ["scenario", "total_cost", "local_cost", "grid_bill", "payments", "manager_budget", "penalty_cost",
               "hours_above_cap", "n_IR_R", "max_cost_residual"]
    print("\nTraining scenarios (solver-selected schedules)")
    print(result.scenarios[columns].to_string(index=False, float_format=lambda v: f"{v:.4f}"))
