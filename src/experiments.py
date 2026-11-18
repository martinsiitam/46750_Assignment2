"""Question 1 sensitivity study: change one contract term at a time and solve R, I and C at every value.

    python main.py --question question1_sweep_discount   # tariff discount beta
    python main.py --question question1_sweep_cap        # cap energy factor f (cap = f * E^R / 24)
    python main.py --question question1_sweep_penalty    # penalty alpha per kWh above the cap

Metrics. Costs are positive; a value is positive when the contract helps. The reference is always R
at the same terms.
    Community   total_cost; value_vs_R = cost of R - cost of the model; pooling_value = cost of I - cost of C;
                n_IR_R / n_IR_I = members not worse off than under R / I; manager_budget of C
    DSO         energy_above_cap, hours_above_cap, max_exceedance, peak_import; exceedance_removed and
                peak_reduction_pct against R; dso_revenue = tariffs + penalties collected
    Flexibility load_deviation_kWh = total |load - reference load|; load_deviation_kWh_slope_<slope> = the same for
                one slope class (e.g. _slope_0.25), which shows which classes shift, and in which order

Break-evens are read from the grid: the zero crossing of value_vs_R is interpolated linearly between the two grid
points around it, and the change in "meets the cap" is given as the bracket of grid points around it.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from src.compare import ir_sets
from src.models.config import CONFIGS, IR_TOL, DispatchConfig
from src.models.dispatch import solve

MEETS_CAP_KWH = 1e-4   # a model "meets the cap" when its energy above the cap is at most this


@dataclass(frozen=True)
class SweepSpec:
    name: str
    param: str              # "beta", "cap_factor" or "alpha"
    values: tuple
    title: str              # the swept term in words, for the figure title
    label: str              # x-axis label of the figure
    base_value: float
    panels: tuple           # metrics drawn in the figure, one panel each
    log_x: bool = False

    def to_config(self, cfg: DispatchConfig, value: float, f_base: float) -> DispatchConfig:
        """The configuration at one sweep point: exactly one contract term changed."""
        if self.param == "beta":
            return replace(cfg, beta=float(value))
        if self.param == "cap_factor":
            return replace(cfg, cap_scale=float(value) / f_base)
        return replace(cfg, alpha=float(value))


# The grids are denser around the transitions found in a first coarse pass. The cap grid reaches f = 7 so that it
# also contains the regime where C's cap no longer binds. The cap and the penalty figures show the cost and the DSO
# metrics; the discount does not move the DSO metrics, so its figure shows the cost only.
SWEEPS: dict[str, SweepSpec] = {
    "discount": SweepSpec(
        name="discount", param="beta", values=tuple(np.round(np.arange(0.0, 1.0001, 0.05), 2)),
        title="tariff discount", label=r"Tariff discount $\beta^{DSO}$", base_value=0.75,
        panels=("total_cost",)),
    "cap": SweepSpec(
        name="cap", param="cap_factor",
        values=(0.8, 0.82, 0.84, 0.86, 0.88, 0.9, 1.0, 1.1, 1.12, 1.14, 1.16, 1.18, 1.2, 1.3, 1.4, 1.5, 1.75, 1.8,
                1.85, 1.9, 1.95, 2.0, 2.25, 2.5, 3.0, 3.25, 3.5, 3.75, 4.0, 5.0, 5.5, 6.0, 6.5, 7.0),
        title="cap", base_value=1.3,
        label=r"Cap energy factor $f$ (cap = $f$ $\times$ daily import with no contract / 24 h)",
        panels=("total_cost", "energy_above_cap", "peak_import")),
    "penalty": SweepSpec(
        name="penalty", param="alpha",
        values=(0.25, 0.5, 1.0, 1.25, 1.5, 1.75, 2.0, 3.0, 4.0, 4.1, 4.2, 4.3, 4.5, 5.0, 6.0, 8.0, 10.0, 15.0, 20.0),
        title="penalty", label=r"Penalty $\alpha^{DSO}$ (DKK/kWh)", base_value=10.0,
        panels=("total_cost", "energy_above_cap", "peak_import"), log_x=True),
}


@dataclass
class SweepResult:
    spec: SweepSpec
    table: pd.DataFrame          # one row per (value, model)
    breakevens: pd.DataFrame     # where a contract starts or stops paying, or meeting the cap
    community: str
    day: str

    def save(self, folder: Path | str) -> list[Path]:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        paths = [folder / f"{self.spec.name}.csv", folder / f"{self.spec.name}_breakeven.csv"]
        self.table.to_csv(paths[0], index=False)
        self.breakevens.to_csv(paths[1], index=False)
        return paths


def run_sweep(community, spec: SweepSpec) -> SweepResult:
    """Solve R, I and C at every value of the swept contract term."""
    f_base = community.contract.capacity_limit_daily_energy_factor
    rows = []
    for value in spec.values:
        results = {model: solve(community, spec.to_config(CONFIGS[model], value, f_base)) for model in ("R", "I", "C")}
        rows += _point_rows(spec, value, results)
    table = pd.DataFrame(rows)
    first_columns = ["sweep", "param", "value", "model"]
    table = table[first_columns + [c for c in table.columns if c not in first_columns]]
    return SweepResult(spec, table, break_evens(table), community.community, community.day)


def _point_rows(spec: SweepSpec, value: float, results: dict) -> list[dict]:
    """One table row per model at one sweep point: its summary plus the metrics measured against R."""
    R = results["R"].summary
    ir_r, ir_i = ir_sets(results["R"], results["I"], results["C"])
    rows = []
    for model, result in results.items():
        row = dict(result.summary)
        row["sweep"] = spec.name
        row["param"] = spec.param
        row["value"] = float(value)
        row["model"] = model
        row["value_vs_R"] = R["total_cost"] - row["total_cost"]                   # > 0: the contract pays
        row["exceedance_removed"] = R["energy_above_cap"] - row["energy_above_cap"]  # kWh
        row["peak_reduction_pct"] = 100 * (R["peak_import"] - row["peak_import"]) / R["peak_import"]
        row["dso_revenue"] = row["tariff_cost"] + row["penalty_cost"]                # DKK
        if model != "R":
            not_worse_off = result.members["total_cost"] <= results["R"].members["total_cost"] + IR_TOL
            row["n_IR_R"] = int(not_worse_off.sum())
        if model == "C":
            row["n_IR_I"] = len(ir_i)
            row["n_IR_both"] = len(ir_r & ir_i)
            row["pooling_value"] = results["I"].summary["total_cost"] - row["total_cost"]   # value of one meter
        rows.append(row)
    return rows


def break_evens(table: pd.DataFrame) -> pd.DataFrame:
    """For I and C: where signing starts or stops paying (value_vs_R = 0) and where the cap starts or stops being
    met, read between neighbouring grid points."""
    rows = []
    for model in ("I", "C"):
        d = table[table["model"] == model].sort_values("value")
        x = d["value"].to_numpy()
        gain = d["value_vs_R"].to_numpy()
        meets_cap = d["energy_above_cap"].to_numpy() <= MEETS_CAP_KWH
        rows += _changes(model, "value_vs_R = 0 (signing pays)", x, gain >= 0, ("starts paying", "stops paying"), gain)
        rows += _changes(model, "meets the cap", x, meets_cap, ("starts", "stops"), None)
    return pd.DataFrame(rows, columns=["model", "event", "value", "lower", "upper", "direction"])


def _changes(model: str, event: str, x: np.ndarray, holds: np.ndarray, labels: tuple, y: np.ndarray | None) -> list:
    """Every place where the condition changes between two grid points. With y given, the crossing y = 0 is
    interpolated linearly; otherwise only the two grid points around the change are reported."""
    changes = [k for k in range(len(x) - 1) if holds[k] != holds[k + 1]]
    if not changes:
        return [{
            "model": model,
            "event": event,
            "value": np.nan,
            "lower": np.nan,
            "upper": np.nan,
            "direction": "always" if holds.all() else "never",
        }]
    rows = []
    for k in changes:
        value = np.nan if y is None else x[k] + (x[k + 1] - x[k]) * y[k] / (y[k] - y[k + 1])
        rows.append({
            "model": model,
            "event": event,
            "value": value,                 # interpolated crossing (only for value_vs_R)
            "lower": x[k],                  # grid point before the change
            "upper": x[k + 1],              # grid point after the change
            "direction": labels[1] if holds[k] else labels[0],
        })
    return rows
