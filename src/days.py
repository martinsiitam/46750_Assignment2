"""One model on every day of the week, read from the CSV files that main.py saved. Nothing is solved again.

    load_days        the saved results of one model, for every day that has a folder results/<question>/<model>/<day>/
    print_days       the numbers of every day in the console
    DaysResult.save  the same numbers in summary.csv, one row per day
    load_members     every member's daily cost under one model on one day (for the member_savings figure)
    load_member_hourly  every member's dispatch in every hour under one model on one day (for the member_flows figure)

The numbers are those of the table in the imports_vs_cap figure:
    members_cost     every member's local cost plus what it pays (its own grid bill, or the manager)
    manager_budget   what the manager keeps: the members' payments minus the grid bill (empty without a manager)
    total_cost       the community cost: the members' local costs plus the grid bill
The cap is set per day (from that day's import with no contract), so it is listed for every day.

DaysResult.worse_off_than_R lists the members whose daily cost (members.csv total_cost, or cost_after_fee for
DP^BB,IR-fee) is above their cost with no contract (model R on the same day) on at least one solved day.

A Question 2 model without a solution on a day keeps only its status. For DP^BB,IR the prices closest to individual
rationality are saved like a result, but they are not the model's solution, so here they count as no solution too
(main.py draws no figures for them either).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from src.data_loader import DAYS
from src.models.config import IR_TOL
from src.models.pricing import PRICING_CONFIGS, TIME_LIMIT
from src.scenario_generation import load_json

DAY_METRICS = ("cap_kW", "daily_import", "peak_import", "hours_above_cap", "energy_above_cap", "members_cost",
               "manager_budget", "total_cost")


@dataclass
class SavedDay:
    day: str                              # d1 ... d7
    weekday: str                          # e.g. "Monday"
    price: np.ndarray                     # the day-ahead price of every hour (DKK/kWh), from weekly_profiles.json
    hourly: pd.DataFrame | None           # hourly.csv of the model, plus the load and PV of all members together
                                          # (from member_hourly.csv); None when the model has no solution that day
    reference_import: pd.Series | None    # the reference model's import minus its export in every hour, when it is
                                          # saved for that day
    status: str                           # how the solve ended ("optimal", "time limit", ...); "" for Question 1


@dataclass
class DaysResult:
    model: str              # the model's symbol, as in the CSV files and in MODEL_NAMES (e.g. "R", "DP^BB")
    reference: str | None   # the model drawn in grey: R for I and C, C for the dynamic-pricing variants
    days: list[SavedDay]    # the saved days, in the order of the week
    missing: list[str]      # the days without a folder yet
    table: pd.DataFrame     # one row per saved day: weekday, status (Question 2) and DAY_METRICS
    worse_off_than_R: set[str]   # members worse off than with no contract on at least one solved day
    n_members: int               # members in the community (0 when no day is solved)

    def save(self, folder: Path) -> list[Path]:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "summary.csv"
        self.table.to_csv(path)
        return [path]


def _read_summary(path: Path) -> pd.Series:
    """summary.csv with its numbers as floats (pandas reads the mixed column as text)."""
    values = pd.read_csv(path, index_col=0)["value"]
    return pd.Series({key: _number(value) for key, value in values.items()}, dtype=object)


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return value


def _status_text(summary: pd.Series) -> str:
    """The status of a Question 2 solve; a solve stopped at the time limit also gives its MIP gap."""
    status = summary["status"]
    return f"{status}, gap {summary['mip_gap']:.0%}" if status == TIME_LIMIT else status


def model_symbol(question: str, model: str) -> str:
    """The model's symbol in the CSV files and in MODEL_NAMES, e.g. ("Q2", "DP_BB") -> "DP^BB"."""
    return PRICING_CONFIGS[model].name if question == "Q2" else model


def _solved(folder: Path, summary: pd.Series) -> bool:
    """Whether the model has a solution saved in the folder ("solution" in summary.csv: DP^BB,IR closest to IR)."""
    return (folder / "hourly.csv").exists() and "solution" not in summary


def load_members(results_dir: Path, question: str, model: str, day_folder: str) -> pd.DataFrame | None:
    """members.csv of one model on one day, with "cost" each member's daily cost (cost_after_fee for DP^BB,IR-fee);
    None when the model has no solution saved for that day."""
    folder = results_dir / question / model / day_folder
    if not (folder / "summary.csv").exists() or not _solved(folder, _read_summary(folder / "summary.csv")):
        return None
    members = pd.read_csv(folder / "members.csv", index_col="member")
    members["cost"] = members.get("cost_after_fee", members["total_cost"])   # DP^BB,IR-fee: with its fees
    return members


def load_member_hourly(results_dir: Path, question: str, model: str, day_folder: str) -> pd.DataFrame | None:
    """member_hourly.csv of one model on one day; None when the model has no solution saved for that day."""
    if load_members(results_dir, question, model, day_folder) is None:
        return None
    return pd.read_csv(results_dir / question / model / day_folder / "member_hourly.csv")


def load_days(results_dir: Path, question: str, model: str, community: str = "base") -> DaysResult:
    """Read the saved results of one model ("R", "I", "C", "DP", "DP_BB", ...) of one question ("Q1" or "Q2")."""
    name = model_symbol(question, model)
    reference = None if model == "R" else ("R" if question == "Q1" else "C")
    week = load_json("weekly_profiles.json")["days"]
    days, missing, rows = [], [], []
    worse_off_than_R, n_members = set(), 0
    for day in DAYS:
        day_folder = day if community == "base" else f"{community}_{day}"
        folder = results_dir / question / model / day_folder
        if not (folder / "summary.csv").exists():
            missing.append(day)
            continue
        s = _read_summary(folder / "summary.csv")
        solved = _solved(folder, s)
        hourly = None
        if solved:
            load_and_pv = pd.read_csv(folder / "member_hourly.csv").groupby("hour")[["load", "pv"]].sum()
            hourly = pd.read_csv(folder / "hourly.csv", index_col=0).join(load_and_pv)
        reference_import = None   # the reference models (R and C) are both Question 1 models
        if reference is not None and (results_dir / "Q1" / reference / day_folder / "hourly.csv").exists():
            reference_hourly = pd.read_csv(results_dir / "Q1" / reference / day_folder / "hourly.csv", index_col=0)
            reference_import = reference_hourly["import"] - reference_hourly["export"]
        weekday = week[day]["name"].split(" (")[0]
        status = _status_text(s) if "status" in s else ""
        days.append(SavedDay(day, weekday, np.array(week[day]["energy_price_DKK_per_kWh"]), hourly, reference_import,
                             status))

        row = {"day": day, "weekday": weekday}
        if question == "Q2":
            row["status"] = status
        row["cap_kW"] = s.get("cap_kW", np.nan)
        if solved:
            row |= {metric: s[metric] for metric in DAY_METRICS[1:5]}
            members = load_members(results_dir, question, model, day_folder)
            row["members_cost"] = members["total_cost"].sum()
            row["manager_budget"] = s.get("manager_budget", np.nan)
            row["total_cost"] = s["total_cost"]
            n_members = len(members)
            no_contract = load_members(results_dir, "Q1", "R", day_folder)
            if name != "R" and no_contract is not None:   # the two costs are matched by member name
                worse_off_than_R |= set(members.index[(members["cost"] - no_contract["cost"]) > IR_TOL])
        rows.append(row)
    table = pd.DataFrame(rows, columns=["day", "weekday"] + (["status"] if question == "Q2" else [])
                         + list(DAY_METRICS)).set_index("day")
    return DaysResult(name, reference, days, missing, table, worse_off_than_R, n_members)


def print_days(res: DaysResult) -> None:
    pd.set_option("display.width", 200)
    print(f"\n========== MODEL {res.model} ON EVERY SAVED DAY (read from the CSV files, nothing solved) ==========")
    print(res.table.round(2).to_string())
    print("Energy: kWh | Power: kW | Costs: DKK | members_cost = local costs + payments; manager_budget = what the "
          "manager keeps; total_cost = community cost")
    if res.missing:
        print(f"Not saved yet: {', '.join(res.missing)}")
