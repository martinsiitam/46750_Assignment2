"""KKT conditions of one member's response to posted prices (Question 2).

Under dynamic pricing the manager posts a price for every hour. Each member then solves its own linear program
(the variables and data are described in src/models/member.py):

    minimise   sum over hours of  price[t] * net_load[t] + linear_disutility * abs_deviation[t] + pv_cost * pv[t]
    subject to the member's appliance constraints (MemberModel).

Because this is a linear program, a schedule is optimal for the member exactly when there are dual values
(one per constraint) such that
    1. every constraint holds (primal feasibility; these constraints are already in the model),
    2. the duals of inequality constraints are non-negative (dual feasibility),
    3. for every variable, its cost equals the value its constraints give it (stationarity), and
    4. for every inequality, either the constraint is tight or its dual is zero (complementarity).
Adding 2-4 to the manager's model forces every member to respond optimally to the prices, so the bilevel problem
becomes one model. Condition 4 is "slack = 0 or dual = 0". It is written as an SOS1 pair, which makes the model a
MILP without having to choose big-M constants.

At such a point the member's cost equals the dual objective (strong duality). This gives the member's payment
    sum over hours of price[t] * net_load[t]  =  dual objective - local cost,
which is linear in the duals, while the left side multiplies two variables. Budget balance and individual
rationality use the linear form.

Dual variables (all >= 0, except the three battery-balance duals, which can have any sign):
    dual_load_min[t], dual_load_max[t]       hourly load limits
    dual_daily_energy                        daily minimum energy: the member's value of one more kWh of daily need
    dual_dev_above[t], dual_dev_below[t]     abs_deviation >= load - reference and >= reference - load
    dual_pv_max[t], dual_pv_min[t]           PV between zero and the available PV
    dual_charge_max/min[t], dual_discharge_max/min[t]   battery power limits
    dual_soc_max/min[k]                      battery state of charge between empty and full (k = 0 ... 24)
    dual_storage[t]                          battery energy balance from hour t to t + 1; minus this dual is the value
                                             of one more kWh stored at the end of hour t (it is negative when stored
                                             energy is worth something)
    dual_soc_initial, dual_soc_final         initial state of charge, and end of day equal to the start
"""
from __future__ import annotations

import gurobipy as gp
import numpy as np
from gurobipy import GRB

from src.models.config import DT
from src.models.member import MemberModel


class MemberKKT:
    """Adds the dual variables, stationarity and complementarity conditions of one member to the model."""

    def __init__(self, model: gp.Model, member: MemberModel, price, price_min: np.ndarray, price_max: np.ndarray,
                 bound_battery_duals: bool = False):
        self.m, self.member, self.data, self.price = model, member, member.data, price
        self.price_min, self.price_max = price_min, price_max   # the limits of the posted price in every hour
        self.bound_battery_duals = bound_battery_duals          # only DP^BB,IR uses it (see _battery_conditions)
        self.T = member.T
        self.pairs: list[tuple[gp.Var, gp.Var]] = []   # (slack, dual) of every complementarity condition
        self.dual_objective = None
        self.payment = None

    def build(self) -> "MemberKKT":
        dual_objective = self._load_conditions() + self._pv_conditions()
        if self.data.has_battery:
            dual_objective += self._battery_conditions()
        self.dual_objective = dual_objective
        # Strong duality: the member's payment for its net load, written linearly in the duals.
        self.payment = dual_objective - self.member.local_cost
        return self

    def _dual(self, name: str, free: bool = False, upper: float = GRB.INFINITY) -> gp.Var:
        """A dual variable. Where stationarity and the price limits give an upper bound, we pass it: bounded duals let
        Gurobi solve the MILP much faster and more accurately (DP^BB: under a minute instead of several)."""
        lower_bound = -GRB.INFINITY if free else 0.0
        return self.m.addVar(lb=lower_bound, ub=max(float(upper), 0.0), name=f"{self.data.consumer_id}_{name}")

    def _complementary(self, name: str, slack_expr, dual: gp.Var, slack_max: float | None = None) -> None:
        """Either the constraint is tight (its slack is zero) or its dual is zero.

        slack_max is the largest slack the constraint can ever have (for example the width of a load range). When it
        is zero the constraint is always tight and nothing needs to be added."""
        if slack_max is not None and slack_max <= 0.0:
            return
        slack = self.m.addVar(lb=0.0, ub=GRB.INFINITY if slack_max is None else slack_max,
                              name=f"{self.data.consumer_id}_{name}_slack")
        self.m.addLConstr(slack == slack_expr, name=f"{self.data.consumer_id}_{name}_slack_def")
        self.m.addSOS(GRB.SOS_TYPE1, [slack, dual])
        self.pairs.append((slack, dual))

    # ------------------------------------------------------------------ load and discomfort
    def _load_conditions(self) -> gp.LinExpr:
        d, v, T = self.data, self.member.var, self.T
        load, deviation = v["load"], v["abs_deviation"]
        discomfort = d.linear_disutility
        # One more kWh of daily need is never worth more than buying it in the dearest hour and paying the discomfort
        # of moving it there.
        daily_energy_max = float(self.price_max.max()) + discomfort
        dual_daily_energy = self._dual("dual_daily_energy", upper=daily_energy_max)
        daily_slack = gp.quicksum(DT * load[t] for t in T) - d.min_daily_energy_kWh
        self._complementary("daily_energy", daily_slack, dual_daily_energy,
                            slack_max=DT * float(sum(d.load_upper_kWh)) - d.min_daily_energy_kWh)
        dual_objective = gp.LinExpr(d.min_daily_energy_kWh * dual_daily_energy)
        for t in T:
            lower, upper, reference = float(d.load_lower_kWh[t]), float(d.load_upper_kWh[t]), float(d.reference_load[t])
            # Bounds from the load stationarity below: a load limit is worth at most the price gap plus the discomfort,
            # and the two discomfort duals add up to the discomfort cost.
            dual_load_min = self._dual(f"dual_load_min[{t}]", upper=DT * (self.price_max[t] + discomfort))
            dual_load_max = self._dual(f"dual_load_max[{t}]",
                                       upper=DT * (daily_energy_max - self.price_min[t] + discomfort))
            dual_dev_above = self._dual(f"dual_dev_above[{t}]", upper=DT * discomfort)
            dual_dev_below = self._dual(f"dual_dev_below[{t}]", upper=DT * discomfort)

            # Stationarity of the load: paying the price for one more kWh in hour t must balance the values of the
            # load limits, the daily minimum and the discomfort constraints that this kWh touches.
            self.m.addLConstr(DT * self.price[t] == dual_load_min - dual_load_max + DT * dual_daily_energy
                              - dual_dev_above + dual_dev_below, name=f"{d.consumer_id}_stationarity_load[{t}]")
            # Stationarity of the deviation: each kWh of deviation costs linear_disutility, shared by the two
            # discomfort constraints. (The bound deviation >= 0 is implied by them and needs no dual.)
            self.m.addLConstr(DT * d.linear_disutility == dual_dev_above + dual_dev_below,
                              name=f"{d.consumer_id}_stationarity_deviation[{t}]")

            self._complementary(f"load_min[{t}]", load[t] - lower, dual_load_min, slack_max=upper - lower)
            self._complementary(f"load_max[{t}]", upper - load[t], dual_load_max, slack_max=upper - lower)
            # At the member's optimum the deviation equals |load - reference|, so the deviation constraint that is
            # not tight has a slack of at most twice the largest deviation the load limits allow. Giving the solver
            # this bound matters a lot for the solve time (DP^BB: about a minute instead of no solution in 600 s).
            largest_deviation = max(upper - reference, reference - lower)
            self._complementary(f"dev_above[{t}]", deviation[t] - load[t] + reference, dual_dev_above,
                                slack_max=2 * largest_deviation)
            self._complementary(f"dev_below[{t}]", deviation[t] + load[t] - reference, dual_dev_below,
                                slack_max=2 * largest_deviation)
            dual_objective += (lower * dual_load_min - upper * dual_load_max
                               - reference * dual_dev_above + reference * dual_dev_below)
        return dual_objective

    # ------------------------------------------------------------------ PV
    def _pv_conditions(self) -> gp.LinExpr:
        d, pv = self.data, self.member.var["pv"]
        dual_objective = gp.LinExpr()
        for t in self.T:
            available = float(d.pv_available[t])
            # Bounds from the PV stationarity below: the gap between the price and the PV cost.
            dual_pv_max = self._dual(f"dual_pv_max[{t}]", upper=DT * (self.price_max[t] - d.pv_marginal_cost))
            dual_pv_min = self._dual(f"dual_pv_min[{t}]", upper=DT * (d.pv_marginal_cost - self.price_min[t]))
            # Stationarity of PV: a kWh of PV costs pv_marginal_cost and saves the price; the difference is taken
            # by the PV limits.
            self.m.addLConstr(DT * (d.pv_marginal_cost - self.price[t]) == dual_pv_min - dual_pv_max,
                              name=f"{d.consumer_id}_stationarity_pv[{t}]")
            self._complementary(f"pv_max[{t}]", available - pv[t], dual_pv_max, slack_max=available)
            self._complementary(f"pv_min[{t}]", pv[t], dual_pv_min, slack_max=available)
            dual_objective -= available * dual_pv_max
        return dual_objective

    # ------------------------------------------------------------------ battery
    def _battery_conditions(self) -> gp.LinExpr:
        """With bound_battery_duals the battery duals get bounds, like the load and PV duals. They come from the value
        of one more kWh stored (minus dual_storage): the battery ends the day as full as it started, so that kWh is
        either sold in some hour (worth eta_discharge * price) or replaces a purchase (worth price / eta_charge).
        Cutting any dual solution to this range gives another valid one, so no response of the member is lost.
        The power and state-of-charge duals follow from their stationarity, as only one limit can be tight at a time.
        Without the switch every bound is infinite, as before."""
        d, v, T = self.data, self.member.var, self.T
        charge, discharge, soc = v["battery_chg"], v["battery_dis"], v["battery_soc"]
        eta_charge, eta_discharge = d.battery_charging_efficiency, d.battery_discharging_efficiency
        p_charge, p_discharge, capacity = d.battery_max_charge_kW, d.battery_max_discharge_kW, d.battery_capacity_kWh
        last = d.n_hours
        if self.bound_battery_duals:
            low_price, high_price = float(self.price_min.min()), float(self.price_max.max())
            value_min = min(eta_discharge * low_price, low_price / eta_charge)
            value_max = max(eta_discharge * high_price, high_price / eta_charge)
        else:
            value_min, value_max = -np.inf, np.inf

        dual_storage = {t: self.m.addVar(lb=-value_max, ub=-value_min, name=f"{d.consumer_id}_dual_storage[{t}]")
                        for t in T}
        dual_soc_initial = self._dual("dual_soc_initial", free=True)
        dual_soc_final = self._dual("dual_soc_final", free=True)
        dual_objective = gp.LinExpr(d.battery_initial_soc_kWh * dual_soc_initial)

        for t in T:
            dual_charge_max = self._dual(f"dual_charge_max[{t}]",
                                         upper=DT * (eta_charge * value_max - self.price_min[t]))
            dual_charge_min = self._dual(f"dual_charge_min[{t}]",
                                         upper=DT * (self.price_max[t] - eta_charge * value_min))
            dual_dis_max = self._dual(f"dual_discharge_max[{t}]",
                                      upper=DT * (self.price_max[t] - value_min / eta_discharge))
            dual_dis_min = self._dual(f"dual_discharge_min[{t}]",
                                      upper=DT * (value_max / eta_discharge - self.price_min[t]))
            # Stationarity of charging: buying one kWh at the price must balance the energy it adds to the battery
            # (eta_charge kWh, each worth minus dual_storage) and the charging limits.
            self.m.addLConstr(DT * self.price[t] == dual_charge_min - dual_charge_max
                              - DT * eta_charge * dual_storage[t], name=f"{d.consumer_id}_stationarity_charge[{t}]")
            # Stationarity of discharging: selling one kWh at the price must balance the energy it takes from the
            # battery (1 / eta_discharge kWh) and the discharging limits.
            self.m.addLConstr(-DT * self.price[t] == dual_dis_min - dual_dis_max
                              + DT / eta_discharge * dual_storage[t],
                              name=f"{d.consumer_id}_stationarity_discharge[{t}]")
            self._complementary(f"charge_max[{t}]", p_charge - charge[t], dual_charge_max, slack_max=p_charge)
            self._complementary(f"charge_min[{t}]", charge[t], dual_charge_min, slack_max=p_charge)
            self._complementary(f"discharge_max[{t}]", p_discharge - discharge[t], dual_dis_max, slack_max=p_discharge)
            self._complementary(f"discharge_min[{t}]", discharge[t], dual_dis_min, slack_max=p_discharge)
            dual_objective -= p_charge * dual_charge_max + p_discharge * dual_dis_max

        for k in range(last + 1):
            dual_soc_max = self._dual(f"dual_soc_max[{k}]", upper=value_max - value_min)
            dual_soc_min = self._dual(f"dual_soc_min[{k}]", upper=value_max - value_min)
            # Stationarity of the stored energy at the start of hour k: it links the energy balance of the hour
            # before (k - 1) and of hour k, and the first and last hour are tied to the initial state of charge.
            balance_terms = (dual_storage[k - 1] if k >= 1 else 0.0) - (dual_storage[k] if k < last else 0.0)
            boundary_terms = (dual_soc_initial - dual_soc_final if k == 0 else 0.0) + (dual_soc_final if k == last
                                                                                        else 0.0)
            self.m.addLConstr(0.0 == dual_soc_min - dual_soc_max + balance_terms + boundary_terms,
                              name=f"{d.consumer_id}_stationarity_soc[{k}]")
            self._complementary(f"soc_max[{k}]", capacity - soc[k], dual_soc_max, slack_max=capacity)
            self._complementary(f"soc_min[{k}]", soc[k], dual_soc_min, slack_max=capacity)
            dual_objective -= capacity * dual_soc_max
        return dual_objective

    # ------------------------------------------------------------------ checks after a solve
    def complementarity_residual(self) -> float:
        """Largest slack * dual over all complementarity pairs (zero when the conditions hold exactly)."""
        return max((abs(slack.X * dual.X) for slack, dual in self.pairs), default=0.0)

    def strong_duality_residual(self) -> float:
        """Difference between the payment computed as price * net load and its linear strong-duality form."""
        payment = sum(DT * self.price[t].X * self.member.net_load[t].getValue() for t in self.T)
        return abs(payment - self.payment.getValue())
