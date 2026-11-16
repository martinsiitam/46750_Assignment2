"""The validation checks the assignment requires (Table 12, "Validation").

    python main.py --question validate_q1
        C with no cap, no discount and tariffs on each member's own flows reproduces R (no contract).
    python main.py --question validate_q2
        DP reproduces C; the posted prices relate to C's internal prices; the KKT reformulation is exact
        (complementarity and strong-duality residuals are zero); the member-hours where members are indifferent;
        DP^BB's budget is balanced against the grid bill rebuilt from the net demand (not only the model's own bill).

Each check prints PASS or FAIL; the command exits with code 1 if any check fails.
"""
from __future__ import annotations

from src.models.config import DT
from src.models.dispatch import solve
from src.models.pricing import DynamicPricing, solve_pricing

COST_TOL = 1e-6        # DKK, for costs of linear programs
WELFARE_TOL = 1e-4     # DKK, for welfare of the MILPs (solved to a small relative gap)
RESIDUAL_TOL = 1e-6    # for the KKT residuals


class Checker:
    def __init__(self):
        self.failed: list[str] = []

    def check(self, name: str, ok: bool, message: str) -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {message}")
        if not ok:
            self.failed.append(name)

    def done(self) -> bool:
        print("\nALL CHECKS PASSED" if not self.failed else f"\nFAILED: {', '.join(self.failed)}")
        return not self.failed


def validate_q1(community) -> bool:
    """The limit case of C must give R's total cost and every member's R cost."""
    ck = Checker()
    R, limit = solve(community, "R"), solve(community, "C_R_limit")
    gap = limit.summary["total_cost"] - R.summary["total_cost"]
    ck.check("Q1-limit-total", abs(gap) <= COST_TOL,
             f"C^R-limit costs {limit.summary['total_cost']:.4f} DKK, R costs {R.summary['total_cost']:.4f} DKK")
    # Each member's cost in the limit case, billed as under R: day-ahead price plus full tariffs on its own flows.
    mh = limit.member_hourly.join(limit.hourly["price"], on="hour")
    grid_cost = DT * ((mh["price"] + community.import_tariff) * mh["import"]
                      - (mh["price"] - community.export_tariff) * mh["export"])
    member_cost = limit.members["local_cost"] + grid_cost.groupby(mh["member"]).sum()
    worst = float((member_cost - R.members["total_cost"]).abs().max())
    ck.check("Q1-limit-members", worst <= COST_TOL, f"every member's cost equals its R cost (largest gap {worst:.1e})")
    return ck.done()


def validate_q2(community) -> bool:
    """DP against C, and the exactness of the KKT reformulation for DP and DP^BB."""
    ck = Checker()
    C = solve(community, "C")
    DP = solve_pricing(community, "DP")
    gap = DP.summary["total_cost"] - C.summary["total_cost"]
    ck.check("Q2-DP-equals-C", abs(gap) <= WELFARE_TOL, f"cost of DP - cost of C = {gap:+.2e} DKK")

    # C's internal prices, posted as fixed prices, must let the members reproduce C.
    fixed = DynamicPricing(community, "DP").build()
    internal_price = C.hourly["internal_price"].to_numpy()
    for t in fixed.T:
        fixed.price[t].LB = fixed.price[t].UB = float(internal_price[t])
    gap_fixed = fixed.solve().summary["total_cost"] - C.summary["total_cost"]
    ck.check("Q2-C-prices", abs(gap_fixed) <= WELFARE_TOL,
             f"with C's internal prices posted, the cost differs from C by {gap_fixed:+.2e} DKK")
    print(f"[INFO] DP's own prices differ from C's internal prices by at most "
          f"{DP.summary['max_price_diff_vs_C']:.4f} DKK/kWh ({DP.summary['hours_price_differs_from_C']} h)")

    DP_BB = solve_pricing(community, "DP_BB")
    for result in (DP, DP_BB):
        s = result.summary
        ck.check(f"Q2-KKT-{result.name}", max(s["max_complementarity_residual"],
                                              s["max_strong_duality_residual"]) <= RESIDUAL_TOL,
                 f"complementarity residual {s['max_complementarity_residual']:.1e}, "
                 f"strong-duality residual {s['max_strong_duality_residual']:.1e}")
        print(f"[INFO] {result.name}: {s['indifferent_member_hours']} indifferent member-hours "
              f"(column 'indifferent' of member_hourly.csv of the model run)")

    # Budget balance must hold against the bill the DSO sends, rebuilt from the net demand outside the model.
    budget = DP_BB.summary["manager_budget_from_net_demand"]
    ck.check("Q2-BB-real-bill", abs(budget) <= WELFARE_TOL,
             f"DP^BB: payments - bill rebuilt from the net demand = {budget:+.2e} DKK")
    return ck.done()
