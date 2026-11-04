"""Question 1 comparison and settlement analysis: R vs I vs C in one run (python main.py --question question1_compare).

Produces every derived number of the report's Q1 section from one command (no manual cross-run arithmetic):
    summary   Table 5 metrics for R, I, C with differences C-R (absolute, %) and C-I
    scalars   savings, combined settled cost, manager budget = congestion rent, IR counts, daily consumption
    members   per member: costs under R and I, C's local cost, payment and settled cost, benefits and IR flags
    by_type   the same benefits averaged by disutility slope and by asset class (marginals: they hide interactions)
    matrix    one row per slope x asset cell: benefits vs R and vs I, IR flags and the benefit decomposition
              d_discomfort + d_pv + d_grid (benchmark minus C) = benefit
    rent      per hour: p_t, lambda_t, mu_t (cap dual), cap_t and the congestion rent cap_t * mu_t

Definitions (signs: a cost is positive, a benefit is positive when the member gains):
    payment_n        = sum_t lambda_t q_{n,t}                      (C's dual settlement, paid to the manager)
    settled_n        = local cost_n + payment_n                     (what member n bears under C)
    benefit_vs_R     = cost_n^R - settled_n ;  benefit_vs_I = cost_n^I - settled_n
    IR vs R (vs I)   : settled_n <= cost_n^R (cost_n^I)             (not worse off than without contract / alone)
    manager budget   = sum_n payment_n - grid bill = sum_t cap_t mu_t   (complementary slackness; checked by V10)
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.models.dispatch import DispatchResult, solve
from src.validation import ir_sets

TABLE5_METRICS = [  # (summary key, label, unit)
    ("total_cost", "Total economic cost", "DKK"), ("local_cost", "Local cost (discomfort + PV)", "DKK"),
    ("grid_bill", "Grid bill", "DKK"), ("daily_import", "Daily grid imports", "kWh"),
    ("daily_export", "Daily grid exports", "kWh"), ("peak_import", "Peak grid import", "kW"),
    ("hours_above_cap", "Hours above the cap", "h"), ("energy_above_cap", "Energy above the cap", "kWh"),
    ("max_exceedance", "Max exceedance", "kW"),
]


ASSET_CLASSES = ["none", "PV", "battery", "PV + battery"]


def _asset_class(archetype: str) -> str:
    assets = archetype.split("+", 1)[1] if "+" in archetype else ""
    return {"": "none", "PV": "PV", "BAT": "battery", "PV+BAT": "PV + battery"}.get(assets, assets)


@dataclass
class CompareResult:
    R: DispatchResult
    I: DispatchResult
    C: DispatchResult
    summary: pd.DataFrame
    scalars: pd.DataFrame
    members: pd.DataFrame
    by_type: pd.DataFrame
    rent: pd.DataFrame
    matrix: pd.DataFrame          # one row per member, ordered slope x asset class, with the benefit decomposition

    def save(self, folder: Path | str) -> list[Path]:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        out = []
        for name, df in (("summary", self.summary), ("scalars", self.scalars), ("members", self.members),
                         ("by_type", self.by_type), ("rent", self.rent), ("matrix", self.matrix)):
            path = folder / f"q1_compare_{name}.csv"
            df.to_csv(path)
            out.append(path)
        return out


def run_compare(community) -> CompareResult:
    R, I, C = solve(community, "R"), solve(community, "I"), solve(community, "C")

    # ---- Table 5 with differences
    rows = []
    for key, label, unit in TABLE5_METRICS:
        r, i, c = R.summary[key], I.summary[key], C.summary[key]
        rows.append(dict(metric=key, label=label, unit=unit, R=r, I=i, C=c, C_minus_R=c - r,
                         C_minus_R_pct=100 * (c - r) / r if r else float("nan"), C_minus_I=c - i))
    summary = pd.DataFrame(rows).set_index("metric")

    # ---- members: both benchmarks and IR flags
    m = pd.DataFrame({
        "archetype": C.members["archetype"], "slope": C.members["slope"],
        "asset_class": C.members["archetype"].map(_asset_class),
        "kappa": pd.Series(community.contract.share),
        "load_kWh": C.members["load"], "net_energy_C_kWh": C.members["net_energy"],
        "cost_R": R.members["total_cost"], "discomfort_R": R.members["discomfort_cost"],
        "cost_I": I.members["total_cost"], "discomfort_I": I.members["discomfort_cost"],
        "local_C": C.members["local_cost"], "discomfort_C": C.members["discomfort_cost"],
        "payment_C": C.members["internal_payment"], "settled_C": C.members["total_cost"],
    })
    m["avg_internal_price_C"] = m["payment_C"] / m["net_energy_C_kWh"].where(m["net_energy_C_kWh"].abs() > 1e-9)
    # What a member pays ABOVE the day-ahead price under C: sum_t (lambda_t - p_t) q_{n,t} (tariff + congestion rent)
    mh = C.member_hourly.join((C.hourly["internal_price"] - C.hourly["price"]).rename("markup"), on="hour")
    m["premium_over_dayahead_C"] = (mh["markup"] * mh["net_load"]).groupby(mh["member"]).sum()
    m["benefit_vs_R"] = m["cost_R"] - m["settled_C"]
    m["benefit_vs_I"] = m["cost_I"] - m["settled_C"]
    # Why a member gains or loses: benefit = change in discomfort + change in PV cost + change in grid bill/payment
    for b, res in (("R", R), ("I", I)):
        m[f"d_discomfort_vs_{b}"] = res.members["discomfort_cost"] - C.members["discomfort_cost"]
        m[f"d_pv_vs_{b}"] = res.members["pv_cost"] - C.members["pv_cost"]
        m[f"d_grid_vs_{b}"] = res.members["grid_cost"] - C.members["internal_payment"]
        parts = m[[f"d_discomfort_vs_{b}", f"d_pv_vs_{b}", f"d_grid_vs_{b}"]].sum(axis=1)
        if (parts - m[f"benefit_vs_{b}"]).abs().max() > 1e-6:
            raise ValueError(f"benefit decomposition vs {b} does not add up")
    ir_r, ir_i = ir_sets(R, I, C)
    m["IR_R"] = m.index.isin(sorted(ir_r))
    m["IR_I"] = m.index.isin(sorted(ir_i))
    m["IR_both"] = m["IR_R"] & m["IR_I"]
    m.index.name = "member"

    # ---- by type (slope class and asset class)
    def agg(group_col: str) -> pd.DataFrame:
        g = m.groupby(group_col)
        out = pd.DataFrame({
            "n": g.size(), "mean_benefit_vs_R": g["benefit_vs_R"].mean(), "min_benefit_vs_R": g["benefit_vs_R"].min(),
            "mean_benefit_vs_I": g["benefit_vs_I"].mean(), "min_benefit_vs_I": g["benefit_vs_I"].min(),
            "n_IR_R": g["IR_R"].sum(), "n_IR_I": g["IR_I"].sum(), "n_IR_both": g["IR_both"].sum(),
            "mean_payment_C": g["payment_C"].mean(), "mean_discomfort_C": g["discomfort_C"].mean(),
            "sum_premium_over_dayahead_C": g["premium_over_dayahead_C"].sum(), "mean_kappa": g["kappa"].mean(),
            "mean_avg_internal_price_C": g["avg_internal_price_C"].mean()})
        out.index = [f"{group_col}={v}" for v in out.index]
        return out
    by_type = pd.concat([agg("slope"), agg("asset_class")])
    by_type.index.name = "group"

    # ---- slope x asset matrix: the averages above hide the interaction, so the matrix is what the analysis reads
    mcols = ["slope", "asset_class", "benefit_vs_R", "benefit_vs_I", "IR_R", "IR_I",
             "d_discomfort_vs_R", "d_pv_vs_R", "d_grid_vs_R", "d_discomfort_vs_I", "d_pv_vs_I", "d_grid_vs_I"]
    matrix = m[mcols].copy()
    matrix["asset_class"] = pd.Categorical(matrix["asset_class"], ASSET_CLASSES, ordered=True)
    matrix = matrix.sort_values(["slope", "asset_class"])
    matrix["asset_class"] = matrix["asset_class"].astype(str)

    # ---- hourly congestion rent
    h = C.hourly
    rent = pd.DataFrame({"price": h["price"], "internal_price": h["internal_price"], "cap": h["cap"],
                         "import": h["import"], "cap_dual": h["cap_dual"].abs()})
    rent["rent"] = rent["cap"] * rent["cap_dual"]
    rent.loc["total"] = [float("nan")] * 5 + [rent["rent"].sum()]

    # ---- scalars quoted in the text (units and definitions travel with the numbers)
    cost_R, cost_I, cost_C = R.summary["total_cost"], I.summary["total_cost"], C.summary["total_cost"]
    s = C.summary
    scal = [
        ("saving_C_vs_R", cost_R - cost_C, "DKK", "cost_R - cost_C (> 0: the community contract pays)"),
        ("saving_C_vs_R_pct", 100 * (cost_R - cost_C) / cost_R, "%", "(cost_R - cost_C) / cost_R"),
        ("saving_I_vs_R", cost_R - cost_I, "DKK", "cost_R - cost_I (> 0: individual contracts pay)"),
        ("saving_C_vs_I", cost_I - cost_C, "DKK", "cost_I - cost_C: value of pooling behind one meter (>= 0)"),
        ("combined_settled_C", m["settled_C"].sum(), "DKK", "sum_n settled_n = cost_C + manager budget"),
        ("payments_C", s["payments"], "DKK", "sum_n payment_n"),
        ("manager_budget_C", s["manager_budget"], "DKK", "payments - grid bill"),
        ("congestion_rent_C", s["congestion_rent"], "DKK", "sum_t cap_t * mu_t (equals the manager budget)"),
        ("n_IR_vs_R", int(m["IR_R"].sum()), "members", "settled_C <= cost_R"),
        ("n_IR_vs_I", int(m["IR_I"].sum()), "members", "settled_C <= cost_I"),
        ("n_IR_both", int(m["IR_both"].sum()), "members", "IR vs R and vs I"),
        ("daily_consumption_min", m["load_kWh"].min(), "kWh", "smallest member daily consumption under C"),
        ("daily_consumption_max", m["load_kWh"].max(), "kWh", "largest member daily consumption under C"),
        ("hours_shared_cap_binding_C", s["hours_shared_cap_binding"], "h", "hours with U_t = cap_t"),
    ]
    scalars = pd.DataFrame(scal, columns=["name", "value", "unit", "definition"]).set_index("name")
    return CompareResult(R, I, C, summary, scalars, m, by_type, rent, matrix)


def print_compare(res: CompareResult) -> None:
    pd.set_option("display.width", 160)
    print("\n========== Q1 COMPARISON: R vs I vs C ==========")
    print(res.summary[["label", "unit", "R", "I", "C", "C_minus_R", "C_minus_R_pct", "C_minus_I"]].round(2).to_string())
    print("\n---------- Settlement of C against both benchmarks (DKK; benefit > 0 = member gains) ----------")
    cols = ["archetype", "kappa", "cost_R", "cost_I", "local_C", "payment_C", "settled_C", "benefit_vs_R",
            "benefit_vs_I", "IR_R", "IR_I"]
    print(res.members[cols].round(3).to_string())
    print("\n---------- By type (marginal averages; they hide the slope x asset interaction) ----------")
    print(res.by_type.round(2).to_string())
    for b in ("R", "I"):
        piv = res.matrix.pivot(index="slope", columns="asset_class", values=f"benefit_vs_{b}")[ASSET_CLASSES]
        print(f"\n---------- Benefit of C vs {b} by slope (rows) x asset class (columns), DKK ----------")
        print(piv.round(2).to_string())
    print("\n---------- Numbers quoted in the text ----------")
    for name, row in res.scalars.iterrows():
        v = row["value"]
        print(f"{name:<28} {v:>10.2f} {row['unit']:<8} {row['definition']}" if isinstance(v, float)
              else f"{name:<28} {v:>10} {row['unit']:<8} {row['definition']}")
