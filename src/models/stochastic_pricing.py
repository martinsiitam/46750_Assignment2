"""Question 3: SDP, the stochastic dynamic-pricing model (report 3.3), and its variants SDP^CC and SDP^CVaR (3.4).

The manager posts one price per hour before the members' preferences are known. The training set holds N equally
likely scenarios y of the members' reference profiles (src/q3_scenarios.py), each with probability phi_y. In every
scenario each member responds optimally to the same prices, so for every scenario the model holds
    the members' appliance models and KKT conditions (src/models/member.py, src/models/member_kkt.py), and
    the connection point: one meter with the cap, its energy balance and the exact grid bill (two SOS1 rules per hour,
    as in Q2: import or export, and excess only when the cap is used up).
The manager chooses the prices to
    maximise   - sum_y phi_y * (local_cost_y + grid_bill_y)                       the expected welfare
    subject to   -delta <= sum_y phi_y * (payments_y - grid_bill_y) <= delta      budget balance in expectation
delta is the budget slack (BUDGET_BALANCE_SLACK_DKK in src/models/config.py, Question 3 only); delta = 0 is exact
balance, one equality. The prices are the first-stage decision; the members' schedules, the meter and the bill are the
second stage, with one copy per scenario. This makes a two-stage stochastic MILP. With one scenario at theta = 1 and
delta = 0 it is DP^det.

The variants are settings of the same model, one at a time (StochasticConfig):
    SDP^CC    at most k = floor(epsilon * N) training scenarios may end outside the band [-BUDGET_TOL, delta]: with a
              deficit (a budget below -BUDGET_TOL) or with a surplus above delta. One binary z_y per scenario;
              z_y = 0 implies -BUDGET_TOL + COST_CHECK_TOL <= payments_y - grid_bill_y <= delta + BUDGET_TOL -
              COST_CHECK_TOL (two Gurobi indicators, no big-M; the margin keeps a budget rebuilt from the schedules
              inside the band), and sum_y z_y <= k. The expected budget rule is kept.
    SDP^CVaR  the objective becomes (1 - lambda) * E[cost] + lambda * CVaR_alpha[cost], alpha = 0.95, in its linear
              form: a free eta and s_y >= 0, s_y >= cost_y - eta, CVaR = eta + sum_y phi_y * s_y / (1 - alpha). With
              N <= 20 equally likely scenarios CVaR_0.95 is the worst training scenario's cost.

Size: every member-hour of every scenario adds a fixed number of variables, constraints and SOS1 pairs, so the model
grows as |N| * |Y| * |T|, plus |Y| * |T| for the meters, |T| prices and one or two budget constraints. SDP^CC adds N
binaries, 2N indicators and one constraint; SDP^CVaR adds N + 1 variables and N constraints.

When a member has several best responses, the solver picks one (optimistic, as in Q2), so the training schedule is
"solver-selected". The replay (src/q3_replay.py) shows what happens when the members choose for themselves.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from src.data_loader import CommunityData
from src.models.config import BUDGET_BALANCE_SLACK_DKK, DT
from src.models.dispatch import _Meter, solve
from src.models.member import MemberModel
from src.models.member_kkt import MemberKKT
from src.models.pricing import (INFEASIBLE, MIP_GAP, NO_SOLUTION_IN_TIME, OPTIMAL, THREADS, TIME_LIMIT, TIME_LIMIT_S,
                                ModelNotSolved)
from src.q3_replay import best_costs, cvar
from src.q3_scenarios import (BUDGET_TOL, COST_CHECK_TOL, IN_SAMPLE_SEED, contract_terms, price_id, scenario_community,
                              scenario_members, scenario_metrics)

CVAR_ALPHA = 0.95
DEFAULT_BUDGET_SLACK = Fraction(str(BUDGET_BALANCE_SLACK_DKK))   # exact, e.g. 2.0 -> 2
BASELINE_TOL_DKK = 0.01   # the N = 1 cost interval must overlap DP^det's within this


def fraction_key(value: Fraction) -> str:
    """A fraction in a folder name, lossless: 1/3 -> 1of3, 2 -> 2."""
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}of{value.denominator}"


@dataclass(frozen=True)
class StochasticConfig:
    """The settings of the stochastic pricing model. At most one variant switch is set:
        epsilon       SDP^CC: the share of training scenarios that may end outside the budget band
        cvar_weight   SDP^CVaR: the weight lambda of CVaR95 in the objective
    budget_slack is delta in DKK (0: exact balance). All three are exact fractions, so k and the folder key are exact."""
    epsilon: Fraction | None = None
    cvar_weight: Fraction | None = None
    budget_slack: Fraction = DEFAULT_BUDGET_SLACK
    bound_battery_duals: bool = False   # see MemberKKT._battery_conditions; a fallback only

    def __post_init__(self):
        if self.epsilon is not None and self.cvar_weight is not None:
            raise ValueError("SDP^CC and SDP^CVaR are separate variants: give epsilon or cvar_weight, not both")
        for label, value in (("epsilon", self.epsilon), ("cvar_weight", self.cvar_weight)):
            if value is not None and not 0 <= value <= 1:
                raise ValueError(f"{label} must lie in [0, 1], not {value}")
        if self.budget_slack < 0:
            raise ValueError(f"the budget slack must be at least 0 DKK, not {self.budget_slack}")

    @property
    def name(self) -> str:
        return "SDP^CC" if self.epsilon is not None else "SDP^CVaR" if self.cvar_weight is not None else "SDP"

    @property
    def key(self) -> str:
        """The folder name, e.g. SDP (exact balance), SDP_slack2, SDP_CC_eps1of3_slack2, SDP_CVaR_lam1of2_slack2."""
        key = "SDP"
        if self.epsilon is not None:
            key += f"_CC_eps{fraction_key(self.epsilon)}"
        if self.cvar_weight is not None:
            key += f"_CVaR_lam{fraction_key(self.cvar_weight)}"
        if self.budget_slack != 0:
            key += f"_slack{fraction_key(self.budget_slack)}"
        return key

    def allowed_violations(self, n_scenarios: int) -> int:
        """SDP^CC's k = floor(epsilon * N), exact."""
        return math.floor(self.epsilon * n_scenarios)

    def settings(self) -> dict:
        """The settings as the summary records them (fractions as text, e.g. "1/3"). band_upper_dkk is the top of
        SDP^CC's band per scenario; an SDP^CC summary without it comes from the earlier deficit-only rule."""
        return {"epsilon": None if self.epsilon is None else str(self.epsilon),
                "cvar_weight": None if self.cvar_weight is None else str(self.cvar_weight),
                "budget_slack_dkk": str(self.budget_slack),
                "band_upper_dkk": None if self.epsilon is None else str(self.budget_slack)}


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
                 start_prices: np.ndarray | None = None, time_limit_s: float = TIME_LIMIT_S, mip_focus: int = 0,
                 log_file: Path | None = None):
        self.community = community
        self.scenarios = scenarios
        self.config = config
        self.start_prices = start_prices    # a partial start (the prices only)
        self.time_limit_s = time_limit_s
        self.mip_focus = mip_focus
        self.log_file = log_file            # Gurobi's log goes here (not to the console); None: no log
        self.members: list[dict[str, MemberModel]] = []   # per scenario: member (without suffix) -> its model
        self.kkt: list[MemberKKT] = []
        self.local_cost, self.grid_bill, self.payments = [], [], []   # per scenario (DKK)
        self.allowed_violations = None      # SDP^CC's k
        self.cvar_value = None              # SDP^CVaR's eta + sum phi s / (1 - alpha)
        self.first_solution_time_s = None

    def build(self) -> "StochasticPricing":
        start = time.perf_counter()
        terms = contract_terms(self.community)
        self.tau_imp, self.tau_exp, self.alpha, self.cap = terms["tau_imp"], terms["tau_exp"], terms["alpha"], terms["cap"]
        self.T = range(self.community.members[0].n_hours)
        self.day_ahead = np.asarray(self.community.energy_price, dtype=float)
        # The range of C's internal prices, as in Q2: what exported energy is worth up to the dearest (penalised) import
        self.price_min = self.day_ahead - self.tau_exp
        self.price_max = self.day_ahead + self.alpha

        self.m = gp.Model(self.config.key)
        if self.log_file is None:
            self.m.setParam("OutputFlag", 0)
        else:
            self.m.setParam("LogToConsole", 0)
            self.m.setParam("LogFile", str(self.log_file))
        self.price = self.m.addVars(self.T, lb=self.price_min.tolist(), ub=self.price_max.tolist(), name="price")
        for k, scenario in enumerate(self.scenarios):
            self._add_scenario(k, scenario)
        self._set_objective()
        self._add_budget_balance()
        if self.config.epsilon is not None:
            self._add_budget_chance_constraint()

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
        """The expected welfare: minus the probability-weighted local costs and grid bills. SDP^CVaR mixes in the
        CVaR of the scenario costs: minus ((1 - lambda) * E[cost] + lambda * CVaR_alpha[cost])."""
        phi = [scenario["probability"] for scenario in self.scenarios]
        cost = [local + bill for local, bill in zip(self.local_cost, self.grid_bill)]
        expected = gp.quicksum(p * c for p, c in zip(phi, cost))
        if self.config.cvar_weight is None:
            self.m.setObjective(-expected, GRB.MAXIMIZE)
            return
        eta = self.m.addVar(lb=-GRB.INFINITY, name="cvar_eta")
        excess = self.m.addVars(len(cost), lb=0.0, name="cvar_excess")
        self.m.addConstrs((excess[k] >= cost[k] - eta for k in range(len(cost))), name="cvar_excess_def")
        self.cvar_value = eta + gp.quicksum(p * excess[k] for k, p in enumerate(phi)) / (1 - CVAR_ALPHA)
        weight = float(self.config.cvar_weight)
        self.m.setObjective(-((1 - weight) * expected + weight * self.cvar_value), GRB.MAXIMIZE)

    def _add_budget_balance(self) -> None:
        """The members' payments cover the grid bill in expectation (not in every scenario), within the slack."""
        phi = [scenario["probability"] for scenario in self.scenarios]
        budget = gp.quicksum(p * (pay - bill) for p, pay, bill in zip(phi, self.payments, self.grid_bill))
        delta = float(self.config.budget_slack)
        if delta == 0:
            self.m.addLConstr(budget == 0, name="budget_balance_in_expectation")
        else:
            self.m.addLConstr(budget >= -delta, name="budget_balance_in_expectation_lower")
            self.m.addLConstr(budget <= delta, name="budget_balance_in_expectation_upper")

    def _add_budget_chance_constraint(self) -> None:
        """SDP^CC: z_y = 0 keeps scenario y's budget inside the band [-BUDGET_TOL, delta]; at most k of the z_y are 1.
        A deficit is a budget below -BUDGET_TOL and a surplus one above delta + BUDGET_TOL, in the training check as in
        the replays; the margin covers the difference between the model's budget and the one rebuilt from the
        schedules (at most COST_CHECK_TOL). One binary serves both sides: no budget lies below and above the band."""
        n = len(self.scenarios)
        delta = float(self.config.budget_slack)
        self.allowed_violations = self.config.allowed_violations(n)
        z = self.m.addVars(n, vtype=GRB.BINARY, name="outside_band")
        for k in range(n):
            budget = self.payments[k] - self.grid_bill[k]
            self.m.addGenConstrIndicator(z[k], False, budget >= -BUDGET_TOL + COST_CHECK_TOL, name=f"no_deficit[{k}]")
            self.m.addGenConstrIndicator(z[k], False, budget <= delta + BUDGET_TOL - COST_CHECK_TOL,
                                         name=f"no_surplus[{k}]")
        self.m.addLConstr(z.sum() <= self.allowed_violations, name="band_count")

    def solve(self) -> StochasticResult:
        def first_solution(model, where):   # the time to the first solution, also when the run ends at the time limit
            if where == GRB.Callback.MIPSOL and self.first_solution_time_s is None:
                self.first_solution_time_s = model.cbGet(GRB.Callback.RUNTIME)

        self.m.optimize(first_solution)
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
        costs = scenarios["total_cost"].to_numpy(dtype=float)
        budgets = scenarios["manager_budget"].to_numpy(dtype=float)
        total_cost, manager_budget = float(phi @ costs), float(phi @ budgets)
        training_cvar = cvar(costs, phi, CVAR_ALPHA)
        objective, bound = float(self.m.ObjVal), float(self.m.ObjBound)
        delta = float(self.config.budget_slack)
        weight = self.config.cvar_weight
        # The rebuilt value of what the solver minimised: the expected cost, or SDP^CVaR's risk objective
        risk_objective = None if weight is None else float((1 - weight) * total_cost + weight * training_cvar)
        objective_gap = -objective - (total_cost if weight is None else risk_objective)
        checks = {
            "max_cost_residual": float(scenarios["max_cost_residual"].max()),   # members respond optimally
            "budget_check": manager_budget - min(max(manager_budget, -delta), delta),   # outside [-delta, delta]
            # The solver's objective against the rebuilt one. For SDP^CVaR one-sided: at a time-limit solution eta and
            # the s_y may be loose, so the model's CVaR can lie above the rebuilt one (cvar_epigraph_slack), never below.
            "objective_check": objective_gap if weight is None else min(objective_gap, 0.0),
            "max_grid_bill_gap": float(scenarios["grid_bill_gap"].max()),     # model bill against rebuilt bill
            "max_complementarity_residual": max(kkt.complementarity_residual() for kkt in self.kkt),
            "max_strong_duality_residual": max(kkt.strong_duality_residual() for kkt in self.kkt),
        }
        # Training scenarios with a deficit, and with a surplus above the slack: the replays' rules at delta = 2 DKK
        deficit_count = int(np.sum(budgets < -BUDGET_TOL))
        surplus_count = int(np.sum(budgets > delta + BUDGET_TOL))
        if self.config.epsilon is not None:
            checks["violation_count_excess"] = max(deficit_count + surplus_count - self.allowed_violations, 0)
        failed = [name for name, value in checks.items() if not abs(value) <= COST_CHECK_TOL]
        # -bound bounds the expected cost only when the objective is the expected cost (also SDP^CVaR at lambda = 0,
        # or at N = 1, where CVaR is the cost); with bounded battery duals it belongs to the restricted model only
        restricted = self.config.bound_battery_duals
        bounds_cost = weight is None or weight == 0 or len(self.scenarios) == 1
        summary = {
            # The run
            "model": self.config.name,
            "policy_key": self.config.key,
            **self.config.settings(),
            "allowed_violations": self.allowed_violations,
            "cvar_alpha": None if weight is None else CVAR_ALPHA,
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
            # The solver's objective: the expected welfare, or minus SDP^CVaR's risk objective (DKK)
            "objective": objective,
            "objective_bound": bound,
            "mip_gap": float(self.m.MIPGap),
            "cost_lower_bound": -bound if bounds_cost and not restricted else None,   # the expected cost is at least this
            "restricted_cost_lower_bound": -bound if bounds_cost and restricted else None,
            # Operating results, probability-weighted over the training scenarios
            "total_cost": total_cost,
            "manager_budget": manager_budget,
            "worst_manager_budget": float(budgets.min()),
            "deficit_count": deficit_count,   # training scenarios with a budget below -BUDGET_TOL
            "surplus_count": surplus_count,   # training scenarios with a budget above delta + BUDGET_TOL
            "energy_above_cap": float(phi @ scenarios["energy_above_cap"].to_numpy(dtype=float)),   # kWh
            "cvar": training_cvar,            # CVaR95 of the training costs: the worst scenario's cost for N <= 20
            "risk_objective": risk_objective,
            "cvar_epigraph_slack": None if weight is None else max(objective_gap, 0.0),
            # The training checks, each at most COST_CHECK_TOL in absolute value
            **checks,
            "training_checks_ok": not failed,
            "training_checks_failed": ";".join(failed),
            # Size and times
            "n_vars": self.m.NumVars,
            "n_constrs": self.m.NumConstrs,
            "n_sos": self.m.NumSOS,
            "n_gen_constrs": self.m.NumGenConstrs,
            "build_time_s": self.build_time_s,
            "first_solution_time_s": self.first_solution_time_s,
            "solve_time_s": self.m.Runtime,
            "benchmark_time_s": benchmark_time_s,
        }
        hourly = pd.DataFrame({"price": self.day_ahead, "internal_price": prices, "cap": self.cap},
                              index=pd.Index(list(self.T), name="hour"))
        return StochasticResult(summary, hourly, scenarios, members)


def baseline_check(summary: dict, dp_det_summary_csv: Path) -> str:
    """The N = 1 check (theta = 1), on the run's proven interval [cost_lower_bound, total_cost]:
        exact balance (delta = 0): the model is DP^det, so the interval must overlap DP^det's proven interval
            [total_cost * (1 - mip_gap), total_cost], which needs an optimal DP^det;
        delta > 0: the model relaxes DP^det, so its optimum lies between C's cost (no pricing model costs less) and
            DP^det's cost (DP^det's solution is feasible for it): the interval must overlap [total_cost_C, total_cost]
            of DP^det's summary. Its optimum may lie strictly below DP^det's.
    Overlaps within BASELINE_TOL_DKK. "passed": this run optimal and overlapping; "inconclusive": this run not
    optimal, no bound, or no valid reference; "failed": optimal without overlap."""
    exact = Fraction(str(summary["budget_slack_dkk"])) == 0
    try:
        det = pd.read_csv(dp_det_summary_csv, index_col=0)["value"]
        det_cost = float(det["total_cost"])
        if exact and det["status"] != OPTIMAL:
            raise ValueError(f"DP^det's status is {det['status']!r}, not optimal")
        reference_low = det_cost * (1 - float(det["mip_gap"])) if exact else float(det["total_cost_C"])
    except (OSError, KeyError, ValueError) as err:
        print(f"\nBaseline check at N = 1: no valid reference in DP^det's summary ({err}): inconclusive")
        return "inconclusive"
    low, high = summary["cost_lower_bound"], summary["total_cost"]
    if summary["status"] != OPTIMAL or low is None:
        verdict = "inconclusive"
    elif low <= det_cost + BASELINE_TOL_DKK and reference_low <= high + BASELINE_TOL_DKK:
        verdict = "passed"
    else:
        verdict = "failed"
    shown = "none" if low is None else f"{low:.5f}"
    reference = "DP^det's proven interval" if exact else "between C's and DP^det's cost"
    print(f"\nBaseline check at N = 1: expected cost in [{shown}, {high:.5f}] DKK, {reference} [{reference_low:.5f}, "
          f"{det_cost:.5f}] DKK (status {summary['status']}): {verdict}")
    return verdict


def save_sdp_no_solution(folder: Path, config: StochasticConfig, status: str, n_scenarios: int, time_limit_s: float,
                         mip_focus: int, elapsed_s: float, start: str) -> list[Path]:
    """Record a run without a solution: a summary.csv with the outcome only, which the replay refuses."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "summary.csv"
    outcome = {"model": config.name, "policy_key": config.key, **config.settings(), "status": status,
               "n_scenarios": n_scenarios, "in_sample_seed": IN_SAMPLE_SEED, "time_limit_s": time_limit_s,
               "mip_focus": mip_focus, "elapsed_s": elapsed_s, "start": start}
    pd.Series(outcome, name="value").to_csv(path, header=True)
    return [path]


def print_stochastic(result: StochasticResult) -> None:
    """The summary, then one line per training scenario."""
    s = result.summary
    first = "none reported" if s["first_solution_time_s"] is None else f"{s['first_solution_time_s']:.1f} s"
    print(f"\n{s['model']} ({s['policy_key']}) on {s['n_scenarios']} training scenarios (seed {s['in_sample_seed']}): "
          f"{s['status']}, MIP gap {s['mip_gap']:.2e}, solve {s['solve_time_s']:.1f} s (first solution {first}, "
          f"build {s['build_time_s']:.1f} s, benchmarks {s['benchmark_time_s']:.1f} s)")
    print(f"  expected total cost {s['total_cost']:.4f} DKK (lower bound "
          f"{s['cost_lower_bound'] if s['cost_lower_bound'] is None else round(s['cost_lower_bound'], 4)})")
    print(f"  expected budget {s['manager_budget']:.2e} DKK (allowed ±{s['budget_slack_dkk']} DKK; worst scenario "
          f"{s['worst_manager_budget']:.4f} DKK, {s['deficit_count']} scenario(s) in deficit, {s['surplus_count']} "
          f"above +{s['budget_slack_dkk']} DKK), expected energy above the cap {s['energy_above_cap']:.4f} kWh")
    if s["epsilon"] is not None:
        print(f"  epsilon {s['epsilon']}: at most {s['allowed_violations']} training scenario(s) outside "
              f"[-{BUDGET_TOL:g}, {s['budget_slack_dkk']}] DKK")
    if s["cvar_weight"] is not None:
        print(f"  lambda {s['cvar_weight']}: risk objective {s['risk_objective']:.4f} DKK, CVaR95 {s['cvar']:.4f} DKK "
              f"(model above the rebuilt value by {s['cvar_epigraph_slack']:.2e} DKK)")
    print(f"  size: {s['n_vars']} variables, {s['n_constrs']} constraints, {s['n_sos']} SOS1 pairs, "
          f"{s['n_gen_constrs']} indicators")
    verdict = "all passed" if s["training_checks_ok"] else f"FAILED: {s['training_checks_failed']}"
    print(f"  training checks (each at most {COST_CHECK_TOL:g} DKK): {verdict}")
    for name in ("max_cost_residual", "budget_check", "objective_check", "max_grid_bill_gap",
                 "max_complementarity_residual", "max_strong_duality_residual", "violation_count_excess"):
        if name in s:
            print(f"    {name:30s}{s[name]: .2e}")
    columns = ["scenario", "total_cost", "local_cost", "grid_bill", "payments", "manager_budget", "penalty_cost",
               "hours_above_cap", "n_IR_R", "max_cost_residual"]
    print("\nTraining scenarios (solver-selected schedules)")
    print(result.scenarios[columns].to_string(index=False, float_format=lambda v: f"{v:.4f}"))
