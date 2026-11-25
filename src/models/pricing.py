"""Question 2: dynamic pricing (DP).

The community manager posts one price per hour, the same for every member. Each member then schedules its own
appliances to minimise its cost at these prices, and pays the price on its net load. The manager pays the grid bill
(day-ahead price, discounted tariffs and the cap penalty) at the connection point.

The manager chooses the prices to maximise the community's welfare: exactly C's objective (minus local costs minus
the grid bill), knowing how every member responds. This is a bilevel problem. It is solved as one MILP by adding each
member's optimality (KKT) conditions to C's model (src/models/member_kkt.py). When a member has several equally good
schedules, the manager may count on the one it prefers (optimistic bilevel).

One model, two switches, giving the three steps the assignment asks for:
    DP              cap only
    DP^BB           + budget balance: the members' payments equal the grid bill
    DP^BB,IR        + individual rationality with one uniform price: no member pays more than under R (no contract)
    DP^BB,IR-fee    + individual rationality with a fixed daily fee per member on top of the uniform price
Prices are limited to [day-ahead price - discounted export tariff, day-ahead price + penalty], the range of C's
internal prices.

Under budget balance the grid bill also appears in a constraint, not only in the objective. The bill at the connection
point is then made exact with two either-or conditions per hour (see _add_exact_grid_bill); Question 1's linear
program is not changed.

The fee variant handles the case where one uniform price cannot make every member individually rational. A fixed fee
changes no member's schedule, so it costs no welfare, and the fees add up to zero, so the budget stays balanced. With
fees, everybody can be made individually rational exactly when the members together pay no more than under R: the
model only adds that aggregate condition, and the fees are then set by a simple rule (see _add_fees).

DP^BB,IR is solved in two steps (see _minimise_ir_shortfall): first the smallest total shortfall against R that one
uniform price can reach, then, if that is zero, the best welfare with every member individually rational.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from src.models.config import CONFIGS, DT, IR_TOL, OPTIMAL_COST_TOL, PRICE_DIFF_TOL, DispatchConfig
from src.models.dispatch import CommunityDispatch, DispatchResult, solve
from src.models.member import MemberModel
from src.models.member_kkt import MemberKKT

MIP_GAP = 1e-4        # relative optimality gap (about 0.04 DKK on a 370 DKK welfare; results are shown to 0.01)
THREADS = 14           # fixed, so that a solve that stops on the gap gives the same answer every time
TIME_LIMIT_S = 600
INDIFFERENCE_TOL_KWH = 1e-4   # a member is indifferent in an hour if its best schedules differ by more than this
# Files a solved variant writes into its folder (see DispatchResult.save and main.py)
RESULT_FILES = ("summary.csv", "members.csv", "hourly.csv", "member_hourly.csv", "imports_vs_cap.png", "prices.png")

# How a solve ended: the "status" in the summaries, the Q2 tables and the cap-sweep figure
OPTIMAL = "optimal"                           # solved to the MIP gap
TIME_LIMIT = "time limit"                     # the best solution found when the time ran out (see its mip_gap)
INFEASIBLE = "infeasible"                     # proven infeasible == the requirements cannot all be met
NO_SOLUTION_IN_TIME = "no solution in time"   # none found within the time limit == not proven infeasible


class ModelNotSolved(RuntimeError):
    """A variant without a solution. Its status says why: INFEASIBLE or NO_SOLUTION_IN_TIME. For DP^BB,IR, `closest`
    is the solution closest to IR that was found, if any (see _minimise_ir_shortfall and save_no_solution)."""

    def __init__(self, variant: str, status: str, closest: DispatchResult | None = None):
        self.closest = closest
        shortfall = ""
        if closest is not None:
            s = closest.summary
            shortfall = (f"; closest to IR found: total shortfall {s['ir_shortfall_total']:.2f} DKK "
                         f"(lower bound {s['ir_shortfall_bound']:.2f} DKK)")
        super().__init__(f"{variant}: {status}{shortfall}")
        self.status = status


@dataclass(frozen=True)
class PricingConfig:
    name: str
    budget_balance: bool = False
    individual_rationality: str | None = None   # None, "hard" (uniform price only) or "fee" (with fixed fees)
    bound_battery_duals: bool = False           # give the battery duals bounds (see MemberKKT._battery_conditions)


PRICING_CONFIGS: dict[str, PricingConfig] = {
    "DP": PricingConfig("DP"),
    "DP_BB": PricingConfig("DP^BB", budget_balance=True),
    "DP_BB_IR": PricingConfig("DP^BB,IR", budget_balance=True, individual_rationality="hard",
                              bound_battery_duals=True),
    "DP_BB_IR_fee": PricingConfig("DP^BB,IR-fee", budget_balance=True, individual_rationality="fee"),
}


class DynamicPricing(CommunityDispatch):
    """C's model plus posted prices, the members' KKT conditions and the chosen requirements."""

    def __init__(self, community, pricing: PricingConfig | str, contract: DispatchConfig = CONFIGS["C"],
                 start: DispatchResult | None = None, time_limit_s: float = TIME_LIMIT_S, verbose: bool = False):
        self.pricing = PRICING_CONFIGS[pricing] if isinstance(pricing, str) else pricing
        self.start = start # solved model to start the search from (default: C at the same terms)
        self.time_limit_s = time_limit_s
        self.ir_shortfall = None   # DP^BB,IR: each member's cost above its cost under R (DKK), see solve
        super().__init__(community, replace(contract, name=self.pricing.name), verbose)

    def build(self) -> "DynamicPricing":
        super().build()   # members, connection point, cap and the welfare objective of C
        # Solve central and case as a start on the same terms
        self.central = solve(self.community, replace(self.config, name="C"))   # C
        self.cost_R = solve(self.community, "R").members["total_cost"] # each member's cost without contract
        p = np.asarray(self.community.energy_price, dtype=float)
        price_min = p - self.tau_exp   # lowest posted price: what exported energy is worth to the community
        price_max = p + self.alpha     # highest posted price: what the dearest (penalised) import costs
        # Confine the price into the limits before starting because we can only get better from here
        self.price = self.m.addVars(self.T, lb=price_min.tolist(), ub=price_max.tolist(), name="price")
        # Each members KKT conditions
        self.kkt = {n: MemberKKT(self.m, member, self.price, price_min, price_max,
                                 self.pricing.bound_battery_duals).build()
                    for n, member in self.members.items()}
        
        if self.pricing.budget_balance:
            # Add two SOS1 rules every hour: 1) can only import or export 2) Use the cap before penalty
            self._add_exact_grid_bill()
            # Connstraint so that the manager breaks even
            self.m.addLConstr(gp.quicksum(k.payment for k in self.kkt.values()) == self.grid_bill,
                              name="budget_balance")
        if self.pricing.individual_rationality is not None:
            # This is either community rationality or single member rationality
            self._add_individual_rationality()

        self.m.setParam("MIPGap", MIP_GAP)
        self.m.setParam("Threads", THREADS)
        self.m.setParam("TimeLimit", self.time_limit_s)
        self.m.setParam("OutputFlag", 0)
        self._start_from(self.start if self.start is not None else self.central)
        return self

    def _add_exact_grid_bill(self) -> None:
        """Make the bill at the connection point the bill the DSO sends, whatever the objective prefers.

        C's model only lists the ways the bill may be written: the import is split into a part below the cap and an
        excess part, and import and export are both free as long as their difference is the community's net demand.
        Minimising the bill picks the true one, which is enough in Question 1 and in DP. Under budget balance the bill
        must also equal the members' payments, and the model could then raise the bill on paper to absorb a surplus
        that nobody pays. Two either-or conditions per hour rule that out (SOS1, as for the members' KKT conditions):
            import and export are not both positive (one connection point has one net flow per hour);
            the excess is positive only when the cap is fully used (the penalty applies only above the cap).
        Then the import is the positive part of the net demand, the export its negative part, and the excess the
        import above the cap."""
        meter = self.shared
        for t in self.T:
            self.m.addSOS(GRB.SOS_TYPE1, [meter.imp[t], meter.exp[t]])
            unused_cap = self.m.addVar(lb=0.0, ub=float(meter.cap[t]), name=f"community_unused_cap[{t}]")
            self.m.addLConstr(unused_cap == float(meter.cap[t]) - meter.below[t], name=f"community_unused_cap_def[{t}]")
            # Meter can show penalized excess only after the cap is fully used. At most one of these two variables to be positive
            self.m.addSOS(GRB.SOS_TYPE1, [meter.excess[t], unused_cap])

    def _add_individual_rationality(self) -> None:
        """Hard: every member's cost (local cost + payment) is at most its cost under R, plus a shortfall that the
        first solve minimises and the second fixes at zero (see _minimise_ir_shortfall).
        Fee: only the members together pay at most what they pay under R; fixed fees then make each member IR."""
        member_costs = {n: member.local_cost + self.kkt[n].payment for n, member in self.members.items()}
        if self.pricing.individual_rationality == "hard":
            self.ir_shortfall = self.m.addVars(list(member_costs), lb=0.0, name="ir_shortfall")
            for n, cost in member_costs.items():
                self.m.addLConstr(cost - self.ir_shortfall[n] <= float(self.cost_R[n]),
                                  name=f"{n}_individual_rationality")
        else:
            self.m.addLConstr(gp.quicksum(member_costs.values()) <= float(self.cost_R.sum()),
                              name="individual_rationality_together")

    def _start_from(self, result: DispatchResult) -> None:
        """Start the search from a solved model: its schedule and its prices (for C: its internal prices). From C,
        DP is feasible and optimal at once; without any start the solver is still 2.8 % from optimal after 600 s. The
        IR variants start from DP^BB, which already balances the budget. Gurobi fills in the missing values.
        With bounded battery duals (DP^BB,IR) the start's duals may lie outside the bounds, so they are left out too:
        the prices and schedules are given, and Gurobi works out the duals that go with them."""
        self.m.update()
        skip_duals = self.pricing.bound_battery_duals
        for var in result.model.getVars():
            same_var = self.m.getVarByName(var.VarName)
            if same_var is not None and not (skip_duals and "_dual_" in var.VarName):
                same_var.Start = var.X
        start_price = result.hourly["internal_price"].to_numpy()
        for t in self.T:
            self.price[t].Start = float(np.clip(start_price[t], self.price[t].LB, self.price[t].UB))

    def solve(self) -> DispatchResult:
        first_solve_s = self._minimise_ir_shortfall() if self.ir_shortfall is not None else 0.0
        self.m.optimize()
        if self.m.SolCount == 0:
            raise ModelNotSolved(self.pricing.name, self._status_without_solution())
        if self.m.Status != GRB.OPTIMAL:
            print(f"[WARN] {self.pricing.name}: time limit reached; best solution kept, MIP gap {self.m.MIPGap:.2e}")
        result = self._extract()
        result.summary["solve_time_s"] += first_solve_s   # DP^BB,IR: both solves
        self._add_pricing_results(result)
        if self.pricing.individual_rationality == "fee":
            self._add_fees(result)
        return result

    def _status_without_solution(self) -> str:
        """Why a solve ended without a solution. Gurobi may only say "infeasible or unbounded". The welfare of any
        variant is at most C's welfare, so the model cannot be unbounded, and that status also means infeasible."""
        statuses = {GRB.INFEASIBLE: INFEASIBLE, GRB.INF_OR_UNBD: INFEASIBLE, GRB.TIME_LIMIT: NO_SOLUTION_IN_TIME}
        return statuses.get(self.m.Status, f"Gurobi status {self.m.Status}")

    def _minimise_ir_shortfall(self) -> float:
        """First solve of DP^BB,IR: how close can one uniform price come to making every member IR?

        With the welfare objective the solver must find prices that meet every member's IR constraint at once. Until it
        does it has nothing, and its bound only says how cheap a solution could be, not whether one exists. So the
        first solve minimises the total shortfall (the DKK by which members are worse off than under R), with budget
        balance and the members' responses kept. The DP^BB start is feasible here, so the solver always has a
        solution, and its bound is the smallest shortfall any uniform price can reach:
            shortfall zero         the second solve maximises welfare with every shortfall fixed at zero, from here
            bound above zero       no uniform price makes every member IR: proven infeasible
            neither in time        no solution in time
        If the shortfall stays above zero, the solution closest to IR is passed on with that status, and main.py
        saves it like a result (see save_no_solution). Returns the time of the first solve (s)."""
        welfare, sense = self.m.getObjective(), self.m.ModelSense
        self.m.setObjective(self.ir_shortfall.sum(), GRB.MINIMIZE)
        self.m.setParam("MIPGapAbs", IR_TOL)   # stop once the shortfall is zero, or its minimum is proven
        self.m.optimize()
        if self.m.SolCount == 0:
            raise ModelNotSolved(self.pricing.name, self._status_without_solution())
        if self.m.ObjVal > IR_TOL:
            # The prices closest to IR; members.csv then shows who is still worse off than under R, and by how much
            closest = self._extract()
            self._add_pricing_results(closest)
            s = closest.summary
            s["status"] = INFEASIBLE if self.m.ObjBound > IR_TOL else NO_SOLUTION_IN_TIME
            s["time_limit_s"] = self.time_limit_s
            s["ir_shortfall_bound"] = self.m.ObjBound   # no uniform price gets the shortfall below this (DKK)
            s["solution"] = "closest to IR found: smallest total shortfall, IR not met, welfare not maximised"
            raise ModelNotSolved(self.pricing.name, s["status"], closest)
        first_solve_s = self.m.Runtime
        # Second solve: the welfare objective, every member IR, starting from the prices just found
        variables = self.m.getVars()
        self.m.setAttr("Start", variables, self.m.getAttr("X", variables))
        for shortfall in self.ir_shortfall.values():
            shortfall.UB = shortfall.Start = 0.0
        self.m.setObjective(welfare, sense)
        self.m.setParam("MIPGapAbs", 1e-10)    # Gurobi's default again
        return first_solve_s

    def _add_fees(self, result: DispatchResult) -> None:
        """Fixed daily fees that make every member individually rational without changing anything else.

        Each member that would pay more than under R gets exactly that shortfall back. The members that pay less than
        under R pay for it, in proportion to how much they gain. The fees add up to zero (the budget stays balanced)
        and nobody ends up worse off than under R, because the members together pay no more than under R."""
        members, s = result.members, result.summary
        gain = (members["cost_R"] - members["total_cost"]).clip(lower=0.0)
        shortfall_total = float(members["ir_shortfall"].sum())
        share_of_gain = gain / gain.sum() if gain.sum() > 0 else gain * 0.0
        members["fee"] = -members["ir_shortfall"] + shortfall_total * share_of_gain   # > 0: the member pays extra
        members["cost_after_fee"] = members["total_cost"] + members["fee"]
        s["fees_transferred"] = shortfall_total     # the rebates in total, which equal what the gaining members pay
        s["n_IR_R_after_fee"] = int((members["cost_after_fee"] <= members["cost_R"] + IR_TOL).sum())

    def _settlement_prices(self) -> np.ndarray:
        """Members pay the posted price (not a dual, which a MILP does not have)."""
        return np.array([self.price[t].X for t in self.T])

    def _cap_values(self) -> None:
        """A MILP has no duals, so the value of the cap is not available under dynamic pricing."""
        return None

    def _add_pricing_results(self, result: DispatchResult) -> None:
        """Comparison with C and R, individual rationality, KKT residuals and indifferent member-hours."""
        s, members, hourly = result.summary, result.members, result.hourly

        # Posted prices next to C's internal prices
        price = hourly["internal_price"].to_numpy()
        internal_price_C = self.central.hourly["internal_price"].to_numpy()
        hourly["internal_price_C"] = internal_price_C
        price_gap = np.abs(price - internal_price_C)

        # Individual rationality: each member's cost against its cost under R (no contract)
        members["cost_R"] = self.cost_R
        members["benefit_vs_R"] = members["cost_R"] - members["total_cost"]
        shortfall = (members["total_cost"] - members["cost_R"]).clip(lower=0.0)
        members["ir_shortfall"] = shortfall.where(shortfall > IR_TOL, 0.0)
        blocking = members.index[members["ir_shortfall"] > 0].tolist()

        # Member-hours in which a member has several equally cheap schedules
        indifferent = indifferent_member_hours(self.community, price)
        member_hours = zip(result.member_hourly["member"], result.member_hourly["hour"])
        result.member_hourly["indifferent"] = [indifferent.get((n, t), "") for n, t in member_hours]

        # Requirements of this variant, and how the solve ended
        s["status"] = OPTIMAL if self.m.Status == GRB.OPTIMAL else TIME_LIMIT
        s["budget_balance"] = self.pricing.budget_balance
        s["individual_rationality"] = str(self.pricing.individual_rationality)
        # Comparison with C at the same contract terms
        s["total_cost_C"] = self.central.summary["total_cost"]
        s["cost_gap_vs_C"] = s["total_cost"] - s["total_cost_C"]       # welfare lost against central dispatch
        s["manager_budget_C"] = self.central.summary["manager_budget"]
        s["max_price_diff_vs_C"] = float(price_gap.max())               # DKK/kWh
        s["hours_price_differs_from_C"] = int((price_gap > PRICE_DIFF_TOL).sum())
        # The manager's budget against the bill the DSO sends, rebuilt outside the model (0 under budget balance)
        s["grid_bill_from_net_demand"] = self._bill_from_net_demand(result)
        s["manager_budget_from_net_demand"] = s["payments"] - s["grid_bill_from_net_demand"]
        # Individual rationality against R
        s["n_IR_R"] = int((members["benefit_vs_R"] >= -IR_TOL).sum())   # members not worse off than under R
        s["ir_shortfall_total"] = float(members["ir_shortfall"].sum())  # DKK missing to make everybody IR
        s["blocking_members"] = ";".join(blocking)
        # Exactness of the KKT reformulation (both are zero when it is exact)
        s["max_complementarity_residual"] = max(k.complementarity_residual() for k in self.kkt.values())
        s["max_strong_duality_residual"] = max(k.strong_duality_residual() for k in self.kkt.values())
        # Size and quality of the MILP solve
        s["n_sos"] = self.m.NumSOS   # SOS1 pairs: the members' complementarity, plus the meter's under budget balance
        s["mip_gap"] = float(self.m.MIPGap)
        s["indifferent_member_hours"] = len(indifferent)


    def _bill_from_net_demand(self, result: DispatchResult) -> float:
        """The grid bill of the day (DKK) computed with plain arithmetic from the community's net demand in every hour
        (the sum of the members' net loads): import is the positive part, export the negative part, and the excess
        is the import above the cap. Nothing here depends on how the model split its meter variables."""
        net_demand = result.member_hourly.groupby("hour")["net_load"].sum().to_numpy()
        imports = np.maximum(net_demand, 0.0)
        exports = np.maximum(-net_demand, 0.0)
        excess = np.maximum(imports - self.cap_profile, 0.0)
        day_ahead = result.hourly["price"].to_numpy()
        hourly_bill = (day_ahead * net_demand + self.tau_imp * (imports - excess) + self.tau_exp * exports
                       + self.alpha * excess)
        return float(DT * hourly_bill.sum())


def solve_pricing(community, pricing: PricingConfig | str, contract: DispatchConfig = CONFIGS["C"],
                  start: DispatchResult | None = None, time_limit_s: float = TIME_LIMIT_S) -> DispatchResult:
    """Build and solve one dynamic-pricing variant at the given contract terms.

    The IR variants start from the DP^BB solution (solved here unless it is given as `start`), so that every command
    and every experiment gives the same result for them."""
    config = PRICING_CONFIGS[pricing] if isinstance(pricing, str) else pricing
    if config.individual_rationality is not None and start is None:
        start = DynamicPricing(community, "DP_BB", contract, time_limit_s=time_limit_s).build().solve()
    return DynamicPricing(community, config, contract, start, time_limit_s).build().solve()


def save_no_solution(folder: Path, variant_name: str, status: str, time_limit_s: float,
                     closest: DispatchResult | None = None) -> list[Path]:
    """Record that a variant has no solution, so that older output files cannot be mistaken for this run: remove
    the previous results of this variant and write a summary.csv that holds only the model and the outcome.
    For DP^BB,IR the solution closest to IR is saved instead, like a result (its summary holds the status, the total
    shortfall, its lower bound and a note). No figures are drawn for it: they would call it the model in which nobody
    is worse off."""
    for old_file in RESULT_FILES:
        (folder / old_file).unlink(missing_ok=True)
    if closest is not None:
        return closest.save(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "summary.csv"
    outcome = {"model": variant_name, "status": status, "time_limit_s": time_limit_s}
    pd.Series(outcome, name="value").to_csv(path, header=True)
    return [path]


def indifferent_member_hours(community, prices: np.ndarray) -> dict[tuple[str, int], str]:
    """Member-hours in which a member has several equally cheap schedules at the posted prices.

    For every member we solve its own problem at the prices, keep its cost at the optimum, and then minimise and
    maximise its load, PV output and battery use in each hour. If the range is wider than INDIFFERENCE_TOL_KWH the
    member does not care how much it uses in that hour. Returns {(member, hour): "load;pv;battery"} for such hours.
    """
    flags: dict[tuple[str, int], str] = {}
    for data in community.members:
        m = gp.Model(f"best_response_{data.consumer_id}")
        m.setParam("OutputFlag", 0)
        member = MemberModel(m, data).build()
        cost = gp.quicksum(DT * float(prices[t]) * member.net_load[t] for t in member.T) + member.local_cost
        m.setObjective(cost, GRB.MINIMIZE)
        m.optimize()
        m.addLConstr(cost <= m.ObjVal + OPTIMAL_COST_TOL, name="keep_optimal_cost")
        quantities = {"load": member.var["load"]}
        if data.has_pv:
            quantities["pv"] = member.var["pv"]
        if data.has_battery:
            quantities["battery"] = {t: member.var["battery_chg"][t] - member.var["battery_dis"][t] for t in member.T}
        for t in member.T:
            loose = []
            for label, quantity in quantities.items():
                m.setObjective(quantity[t], GRB.MINIMIZE)
                m.optimize()
                low = m.ObjVal
                m.setObjective(quantity[t], GRB.MAXIMIZE)
                m.optimize()
                if m.ObjVal - low > INDIFFERENCE_TOL_KWH:
                    loose.append(label)
            if loose:
                flags[(data.consumer_id, t)] = ";".join(loose)
    return flags
