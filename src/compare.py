"""Question 1 comparison and settlement: R vs I vs C in one run (python main.py --question question1_compare).

Outputs (CSV in results/Q1/compare/<day>/):
    summary   one row per metric, with the values of R, I and C and the differences C - R and C - I:
              the Table 5 metrics, the settlement totals of C and the number of members not worse off
    members   one row per member: its cost under R and I; under C its local cost, payment and settled cost; the
              benefit of C against R and against I; and whether the member is not worse off (individually rational)

Definitions (a cost is positive; a benefit is positive when the member gains):
    payment        = sum over hours of C's internal price * the member's net load (paid to the manager)
    settled cost   = local cost + payment
    benefit vs R   = cost under R - settled cost;  benefit vs I = cost under I - settled cost
    manager budget = payments - grid bill, which equals the congestion rent (sum over hours of cap * cap value)

Rebates over the week (python main.py --weekly_rebates), read from the saved comparisons of all seven days, nothing is
solved. The manager pays each member back what it pays above its cheaper alternative (R or I), settled in two ways:
    settled daily   each day, rebate = max(0, settled cost - min(cost under R, cost under I)) of that day
    settled weekly  once, the same with the member's costs summed over the week
Outputs (CSV in results/Q1/compare/days/):
    rebates_days     one row per day: the manager budget, the rebates settled that day and what is left; then the week
                     settled daily (the sum of the days) and settled weekly
    rebates_members  one row per member: its costs over the week under R, I and C, its cheaper alternative, its
                     benefit of C against R, and its rebate settled daily (summed over the days) and weekly
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.data_loader import DAYS
from src.models.config import IR_TOL
from src.models.dispatch import DispatchResult, solve

TABLE5_METRICS = [   # (summary key, label, unit)
    ("total_cost", "Total economic cost", "DKK"),
    ("local_cost", "Local cost (discomfort + PV)", "DKK"),
    ("grid_bill", "Grid bill", "DKK"),
    ("daily_import", "Daily grid imports", "kWh"),
    ("daily_export", "Daily grid exports", "kWh"),
    ("peak_import", "Peak grid import", "kW"),
    ("hours_above_cap", "Hours above the cap", "h"),
    ("energy_above_cap", "Energy above the cap", "kWh"),
    ("max_exceedance", "Max exceedance", "kW"),
]
SETTLEMENT_METRICS = [   # only C has a manager
    ("payments", "Member payments to the manager", "DKK"),
    ("manager_budget", "Manager budget (payments - grid bill)", "DKK"),
    ("congestion_rent", "Congestion rent (sum of cap * cap value)", "DKK"),
]
ASSET_CLASSES = ["none", "PV", "battery", "PV + battery"]
_ASSETS_BY_SUFFIX = {"": "none", "PV": "PV", "BAT": "battery", "PV+BAT": "PV + battery"}


def asset_class(archetype: str) -> str:
    """'L2+PV+BAT' -> 'PV + battery', 'L3' -> 'none'."""
    return _ASSETS_BY_SUFFIX[archetype.split("+", 1)[1] if "+" in archetype else ""]


def ir_sets(R: DispatchResult, I: DispatchResult, C: DispatchResult) -> tuple[set, set]:
    """Members not worse off under C's settlement than under R, and than under I."""
    settled = C.members["total_cost"]
    ir_r = {n for n in settled.index if settled[n] <= R.members.loc[n, "total_cost"] + IR_TOL}
    ir_i = {n for n in settled.index if settled[n] <= I.members.loc[n, "total_cost"] + IR_TOL}
    return ir_r, ir_i


@dataclass
class CompareResult:
    R: DispatchResult
    I: DispatchResult
    C: DispatchResult
    summary: pd.DataFrame
    members: pd.DataFrame

    def save(self, folder: Path | str) -> list[Path]:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        paths = [folder / "summary.csv", folder / "members.csv"]
        self.summary.to_csv(paths[0])
        self.members.to_csv(paths[1])
        return paths


def run_compare(community) -> CompareResult:
    R, I, C = solve(community, "R"), solve(community, "I"), solve(community, "C")
    members = _member_table(R, I, C)
    return CompareResult(R, I, C, _summary(R, I, C, members), members)


def _summary(R: DispatchResult, I: DispatchResult, C: DispatchResult, members: pd.DataFrame) -> pd.DataFrame:
    """One row per metric: the values of R, I and C, and the differences of C against R and against I."""
    values = {}   # metric -> (label, unit, value under R, under I, under C)
    for key, label, unit in TABLE5_METRICS:
        values[key] = (label, unit, R.summary[key], I.summary[key], C.summary[key])
    for key, label, unit in SETTLEMENT_METRICS:
        values[key] = (label, unit, None, None, C.summary[key])
    values["not_worse_off_than_R"] = ("Members not worse off than under R", "members", None,
                                      int((members["cost_I"] <= members["cost_R"] + IR_TOL).sum()),
                                      int(members["IR_R"].sum()))
    values["not_worse_off_than_I"] = ("Members not worse off than under I", "members", None, None,
                                      int(members["IR_I"].sum()))

    rows = []
    for key, (label, unit, r, i, c) in values.items():
        rows.append({
            "metric": key,
            "label": label,
            "unit": unit,
            "R": r,
            "I": i,
            "C": c,
            "C_minus_R": c - r if r is not None else None,
            "C_minus_R_pct": 100 * (c - r) / r if r else None,
            "C_minus_I": c - i if i is not None else None,
        })
    return pd.DataFrame(rows).set_index("metric")


def _member_table(R: DispatchResult, I: DispatchResult, C: DispatchResult) -> pd.DataFrame:
    """One row per member: its costs under R, I and C (DKK), and whether C makes it better or worse off."""
    m = pd.DataFrame({
        # Who the member is
        "archetype": C.members["archetype"],                    # slope class and assets, e.g. "L3+PV"
        "slope": C.members["slope"],                            # discomfort cost per kWh of deviation
        "asset_class": C.members["archetype"].map(asset_class), # none, PV, battery, PV + battery
        # Cost without a contract (R)
        "cost_R": R.members["total_cost"],
        "discomfort_R": R.members["discomfort_cost"],
        # Cost with an individual contract (I)
        "cost_I": I.members["total_cost"],
        "discomfort_I": I.members["discomfort_cost"],
        # Cost under the community contract (C): own local cost plus the payment to the manager
        "local_C": C.members["local_cost"],
        "discomfort_C": C.members["discomfort_cost"],
        "payment_C": C.members["internal_payment"],
        "settled_C": C.members["total_cost"],
    })
    m["benefit_vs_R"] = m["cost_R"] - m["settled_C"]   # > 0: the member gains from C compared with R
    m["benefit_vs_I"] = m["cost_I"] - m["settled_C"]   # > 0: the member gains from C compared with I
    ir_r, ir_i = ir_sets(R, I, C)
    m["IR_R"] = m.index.isin(sorted(ir_r))             # not worse off than under R
    m["IR_I"] = m.index.isin(sorted(ir_i))             # not worse off than under I
    m["IR_both"] = m["IR_R"] & m["IR_I"]
    m.index.name = "member"
    return m


def print_compare(res: CompareResult) -> None:
    pd.set_option("display.width", 160)
    print("\n========== Q1 COMPARISON: R vs I vs C ==========")
    print(res.summary[["label", "unit", "R", "I", "C", "C_minus_R", "C_minus_R_pct", "C_minus_I"]].round(2).to_string())
    print("\n---------- Settlement of C against both benchmarks (DKK; benefit > 0 = member gains) ----------")
    cols = ["archetype", "cost_R", "cost_I", "local_C", "payment_C", "settled_C", "benefit_vs_R", "benefit_vs_I",
            "IR_R", "IR_I"]
    print(res.members[cols].round(3).to_string())
    for benchmark in ("R", "I"):
        table = res.members.pivot(index="slope", columns="asset_class", values=f"benefit_vs_{benchmark}")
        print(f"\n---------- Benefit of C vs {benchmark} by slope (rows) x asset class (columns), DKK ----------")
        print(table[ASSET_CLASSES].round(2).to_string())


@dataclass
class WeeklyRebates:
    days: pd.DataFrame      # one row per day, then the week settled daily and settled weekly
    members: pd.DataFrame   # one row per member, with its costs summed over the week

    def save(self, folder: Path | str) -> list[Path]:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        paths = [folder / "rebates_days.csv", folder / "rebates_members.csv"]
        self.days.to_csv(paths[0])
        self.members.to_csv(paths[1])
        return paths


def missing_compare_days(results_dir: Path, community: str = "base") -> list[str]:
    """The days without a saved comparison (python main.py --question question1_compare --day <day>)."""
    return [day for day in DAYS if not (results_dir / "Q1" / "compare" / _day_folder(community, day)
                                        / "members.csv").exists()]


def load_weekly_rebates(results_dir: Path, community: str = "base") -> WeeklyRebates:
    """The rebates of every day and of the week, from the saved comparisons of all seven days."""
    day_rows, members_by_day = {}, []
    for day in DAYS:
        folder = results_dir / "Q1" / "compare" / _day_folder(community, day)
        members = pd.read_csv(folder / "members.csv", index_col="member")
        budget = float(pd.read_csv(folder / "summary.csv", index_col="metric").loc["manager_budget", "C"])
        rebates = _rebates(members).sum()
        day_rows[day] = {"manager_budget": budget, "rebates": rebates, "left": budget - rebates}
        members_by_day.append(members)

    week = sum(m[["cost_R", "cost_I", "settled_C"]] for m in members_by_day)   # each member's costs over the week
    week.insert(0, "archetype", members_by_day[0]["archetype"])
    week["cheaper"] = (week["cost_I"] < week["cost_R"]).map({True: "I", False: "R"})
    week["benefit_vs_R"] = week["cost_R"] - week["settled_C"]
    week["rebate_daily"] = sum(_rebates(m) for m in members_by_day)
    week["rebate_weekly"] = _rebates(week)

    budget = sum(row["manager_budget"] for row in day_rows.values())
    day_rows["week settled daily"] = {"manager_budget": budget, "rebates": week["rebate_daily"].sum(),
                                      "left": budget - week["rebate_daily"].sum()}
    day_rows["week settled weekly"] = {"manager_budget": budget, "rebates": week["rebate_weekly"].sum(),
                                       "left": budget - week["rebate_weekly"].sum()}
    days = pd.DataFrame.from_dict(day_rows, orient="index")
    days.index.name = "day"
    return WeeklyRebates(days, week)


def _rebates(members: pd.DataFrame) -> pd.Series:
    """What each member pays under C above its cheaper alternative (R or I), and 0 if it pays less."""
    return (members["settled_C"] - members[["cost_R", "cost_I"]].min(axis=1)).clip(lower=0)


def _day_folder(community: str, day: str) -> str:
    return day if community == "base" else f"{community}_{day}"


def print_weekly_rebates(res: WeeklyRebates) -> None:
    pd.set_option("display.width", 160)
    print("\n========== Q1 REBATES OVER THE WEEK (read from the saved comparisons, nothing solved) ==========")
    print(res.days.round(2).to_string())
    short = [day for day in DAYS if res.days.loc[day, "left"] < -IR_TOL]
    print(f"Settled daily, the rebates exceed the manager budget on: {', '.join(short) if short else 'no day'}")
    print("\n---------- Each member over the week (DKK; benefit > 0 = the member gains from C) ----------")
    print(res.members.round(2).to_string())
