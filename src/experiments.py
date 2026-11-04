"""Question 1 contract sensitivity study: one-dimensional sweeps of the contract terms (R-Q1-008).

    python main.py --question question1_sweep_discount   # beta^DSO, cap and penalty at the base case
    python main.py --question question1_sweep_cap        # cap energy factor f (cap = f E^R / 24)
    python main.py --question question1_sweep_penalty    # alpha^DSO (check: when does the soft cap stop binding?)

Every point solves R, I and C under the SAME contract terms (one change from the base case at a time). R does not
depend on beta or alpha, but its energy above the cap is evaluated against each swept cap (R is re-solved, with the
D13 tie-break selecting its DSO-best optimal schedule for that cap). I and C use the D14 flow selection
(min_gross_exchange), so reported gross flows contain no zero-cost cancelling import/export (relevant at beta = 1).
`run_sweep` takes the models as a parameter, so the Question 2 pricing variants can be swept on the same specs.

Metrics (DECISIONS D12). Signs: costs positive; a value/benefit is positive when the contract helps.
  Community   total_cost                 -objective, DKK                          reference: R at the same terms
              value_vs_R                 cost_R - cost_M (> 0: signing pays)      reference: R
              pooling_value (C rows)     cost_I - cost_C (>= 0)                   reference: I
              n_IR_R / n_IR_I            members not worse off than under R / I   reference: R, I
              manager_budget (C rows)    payments - grid bill = congestion rent   reference: budget balance (0)
  DSO         energy_above_cap, hours_above_cap, max_exceedance, peak_import       reference: R vs the same cap
              exceedance_removed         E_above,R - E_above,M, kWh               reference: R
              peak_reduction_pct         100 (peak_R - peak_M) / peak_R           reference: R
              dso_revenue                tariffs + penalties collected, DKK       reference: R's revenue
              cost_per_kWh_removed       (rev_R - rev_M) / exceedance_removed      reference: R (DSO's price of flexibility)
  Feasibility min_possible_excess        least penalised excess the appliances allow at these terms, kWh
              (I, C rows)                (> 0: exceeding is unavoidable; 0: any exceedance is an economic choice)
  Flexibility load_deviation_kWh         sum |l - l_ref|, kWh                     reference: R

Thresholds (`break_evens`). A sign change or regime change found between two grid points is then located by
bisection on fresh solves (tolerance in the CSV), so a reported threshold is not just the first sampled point. Every
event carries its bracket [lower, upper] and its method; monotonicity inside the bracket is assumed and stated.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
from gurobipy import GRB

from src.models.config import CONFIGS, DispatchConfig
from src.models.dispatch import CommunityDispatch, solve
from src.validation import EXPECTED_BASE_D1, TOL_REPORT, ir_sets

PARAMS = ("beta", "cap_factor", "alpha")
COMPLY_TOL_KWH = 1e-4       # "meets the cap": energy above the cap <= this (same order as CAP_TOL_KW)
BISECT_TOL = 1e-3           # width of the final bracket of every threshold, in units of the swept term
FLOW_SELECTION = {"R": "min_exceedance", "I": "min_gross_exchange", "C": "min_gross_exchange"}   # D13, D14


@dataclass(frozen=True)
class SweepSpec:
    name: str
    param: str              # "beta" | "cap_factor" | "alpha"
    values: tuple
    label: str              # x-axis label
    symbol: str             # short symbol used in titles
    base_value: float
    log_x: bool = False

    def to_config(self, cfg: DispatchConfig, value: float, f_base: float) -> DispatchConfig:
        """The configuration of one sweep point: exactly one contract term changed."""
        if self.param == "beta":
            return replace(cfg, beta=float(value))
        if self.param == "cap_factor":
            return replace(cfg, cap_scale=float(value) / f_base)
        if self.param == "alpha":
            return replace(cfg, alpha=float(value))
        raise ValueError(f"unknown sweep parameter {self.param!r}; expected one of {PARAMS}")


# Grids: a coarse pass first; points were then added around the transitions (cap: 0.8-0.9, 1.1-1.2, 1.75-2.0,
# 3.0-4.0; penalty: 1-2, 4-5). The cap grid reaches f = 7 so that it contains the slack-cap regime of C (no-cap
# peak 43.4 kW, i.e. f ~ 6.0). Exact thresholds come from bisection, not from these grids.
SWEEPS: dict[str, SweepSpec] = {
    "discount": SweepSpec("discount", "beta", tuple(np.round(np.arange(0.0, 1.0001, 0.05), 2)),
                          r"Tariff discount $\beta^{DSO}$", "β", 0.75),
    "cap": SweepSpec("cap", "cap_factor",
                     (0.8, 0.82, 0.84, 0.86, 0.88, 0.9, 1.0, 1.1, 1.12, 1.14, 1.16, 1.18, 1.2, 1.3, 1.4, 1.5, 1.75, 1.8,
                      1.85, 1.9, 1.95, 2.0, 2.25, 2.5, 3.0, 3.25, 3.5, 3.75, 4.0, 5.0, 5.5, 6.0, 6.5, 7.0),
                     r"Cap energy factor $f$ (cap $= f\,E^R/24$)", "f", 1.3),
    "penalty": SweepSpec("penalty", "alpha", (0.25, 0.5, 1.0, 1.25, 1.5, 1.75, 2.0, 3.0, 4.0, 4.1, 4.2, 4.3, 4.5, 5.0,
                                              6.0, 8.0, 10.0, 15.0, 20.0),
                         r"Penalty $\alpha^{DSO}$ (DKK/kWh)", "α", 10.0, log_x=True),
}


@dataclass
class SweepResult:
    spec: SweepSpec
    table: pd.DataFrame          # one row per (value, model): summary + derived metrics
    members: pd.DataFrame        # one row per (value, model, member)
    breakevens: pd.DataFrame     # thresholds: welfare break-evens and regime changes, bisected
    community: str
    day: str

    def save(self, folder: Path | str) -> list[Path]:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        stem = f"q1_sweep_{self.spec.name}"
        out = [folder / f"{stem}.csv", folder / f"{stem}_members.csv", folder / f"{stem}_breakeven.csv"]
        self.table.to_csv(out[0], index=False)
        self.members.to_csv(out[1], index=False)
        self.breakevens.to_csv(out[2], index=False)
        return out


# ------------------------------------------------------------------------------------------------ solving one point
def _config(model: str, spec: SweepSpec, value: float, f_base: float) -> DispatchConfig:
    cfg = replace(CONFIGS[model], tie_break=FLOW_SELECTION.get(model, CONFIGS[model].tie_break))
    return spec.to_config(cfg, value, f_base)


def min_possible_excess(community, cfg: DispatchConfig) -> float:
    """Least penalised excess the appliance constraints allow under cfg (economic objective ignored).

    0 means every exceedance in the economic optimum is a CHOICE (cheaper than more flexibility); > 0 means some
    exceedance is physically unavoidable at this cap.
    """
    if cfg.cap == "none":
        return 0.0
    d = CommunityDispatch(community, replace(cfg, tie_break=None)).build()
    meters = [d.shared] if d.shared is not None and d.shared.cap is not None else \
        [mt for mt in d.member_meters.values() if mt.cap is not None]
    d.m.setObjective(sum(mt.excess[t] for mt in meters for t in d.T), GRB.MINIMIZE)
    d.m.optimize()
    if d.m.Status != GRB.OPTIMAL:
        raise RuntimeError(f"{cfg.name}: min-excess feasibility LP failed, status {d.m.Status}")
    return float(d.m.ObjVal)


def _point(community, spec: SweepSpec, value: float, models, f_base: float) -> dict:
    return {m: solve(community, _config(m, spec, value, f_base)) for m in models}


def run_sweep(community, spec: SweepSpec, models=("R", "I", "C")) -> SweepResult:
    if "R" not in models:
        raise ValueError("R is the reference of every metric and must be in the sweep")
    f_base = community.contract.capacity_limit_daily_energy_factor
    rows, member_rows = [], []
    for value in spec.values:
        res = _point(community, spec, value, models, f_base)
        R = res["R"]
        s_r = R.summary
        rev_r = s_r["tariff_cost"] + s_r["penalty_cost"]
        ir = ir_sets(R, res["I"], res["C"]) if {"I", "C"} <= set(models) else None
        for m, r in res.items():
            s = dict(r.summary)
            s.update(sweep=spec.name, param=spec.param, value=float(value), model=m)
            s["value_vs_R"] = s_r["total_cost"] - s["total_cost"]
            s["exceedance_removed"] = s_r["energy_above_cap"] - s["energy_above_cap"]
            s["peak_reduction_pct"] = 100 * (s_r["peak_import"] - s["peak_import"]) / s_r["peak_import"]
            s["dso_revenue"] = s["tariff_cost"] + s["penalty_cost"]
            s["revenue_forgone"] = rev_r - s["dso_revenue"]
            s["cost_per_kWh_removed"] = (s["revenue_forgone"] / s["exceedance_removed"]
                                         if s["exceedance_removed"] > 1e-6 else np.nan)
            s["n_IR_R"] = int((r.members["total_cost"] <= R.members["total_cost"] + 1e-6).sum()) if m != "R" else np.nan
            s["min_possible_excess"] = (min_possible_excess(community, _config(m, spec, value, f_base))
                                        if m != "R" else np.nan)
            if m == "C" and ir is not None:
                s["n_IR_I"] = len(ir[1])
                s["n_IR_both"] = len(ir[0] & ir[1])
                s["pooling_value"] = res["I"].summary["total_cost"] - s["total_cost"]
            rows.append(s)
            for n, mr in r.members.iterrows():
                member_rows.append(dict(sweep=spec.name, value=float(value), model=m, member=n, archetype=mr["archetype"],
                                        slope=mr["slope"], total_cost=mr["total_cost"],
                                        discomfort_cost=mr["discomfort_cost"]))
        _check_point(spec, value, res)
    table = pd.DataFrame(rows)
    lead = ["sweep", "param", "value", "model"]
    table = table[lead + [c for c in table.columns if c not in lead]]
    _check_sweep(community, spec, table, f_base)
    breakevens = break_evens(community, spec, table, models, f_base)
    return SweepResult(spec, table, pd.DataFrame(member_rows), breakevens, community.community, community.day)


# ------------------------------------------------------------------------------------------------ built-in checks
def _check_point(spec: SweepSpec, value: float, res: dict) -> None:
    """Hard checks at every sweep point: a failure is a bug or a broken assumption, not a result."""
    where = f"sweep {spec.name}, {spec.param} = {value}"
    if "I" in res and "C" in res and res["C"].summary["total_cost"] > res["I"].summary["total_cost"] + 1e-6:
        raise RuntimeError(f"{where}: cost(C) > cost(I), which contradicts V4")
    if "C" in res:
        s = res["C"].summary
        if abs(s["manager_budget"] - s["congestion_rent"]) > 1e-6 * max(1.0, abs(s["manager_budget"])):
            raise RuntimeError(f"{where}: manager budget {s['manager_budget']} != congestion rent {s['congestion_rent']}")
    for m, r in res.items():   # D14: the selected flows contain no cancelling import/export
        if r.summary["simultaneous_exchange_kWh"] > 1e-6:
            raise RuntimeError(f"{where}: {m} imports and exports simultaneously "
                               f"({r.summary['simultaneous_exchange_kWh']:.6f} kWh)")


def _check_sweep(community, spec: SweepSpec, table: pd.DataFrame, f_base: float) -> None:
    r = table[table["model"] == "R"]
    if spec.param in ("beta", "alpha"):     # R has no contract: nothing about it may move
        for col in ("total_cost", "energy_above_cap", "peak_import"):
            if r[col].max() - r[col].min() > 1e-6:
                raise RuntimeError(f"sweep {spec.name}: R's {col} varies along {spec.param} (it has no contract)")
    if community.community == "base" and community.day == "d1":   # the base point must reproduce V1
        base = table[np.isclose(table["value"], spec.base_value)]
        for m, expected in EXPECTED_BASE_D1.items():
            row = base[base["model"] == m]
            if row.empty:
                continue
            for key, v in expected.items():
                if abs(float(row[key].iloc[0]) - v) > TOL_REPORT + 1e-9:
                    raise RuntimeError(f"sweep {spec.name}: base point {m}.{key} = {float(row[key].iloc[0]):.4f} "
                                       f"differs from the reported {v}")
    c = table[table["model"] == "C"]
    if spec.param == "cap_factor" and not c.empty:    # slack cap (zero rent) must coincide with the no-cap optimum
        no_cap = solve(community, replace(CONFIGS["C"], name="C^no-cap", cap="none")).summary["total_cost"]
        for _, row in c[c["congestion_rent"] <= 1e-6].iterrows():
            if abs(row["total_cost"] - no_cap) > 1e-6:
                raise RuntimeError(f"sweep cap: f = {row['value']} has zero cap rent but cost {row['total_cost']:.6f} "
                                   f"!= no-cap cost {no_cap:.6f}")


# ------------------------------------------------------------------------------------------------ thresholds
def _bisect(pred, lo: float, hi: float, p_lo: bool) -> tuple[float, float, int]:
    """Shrink [lo, hi] (pred(lo) = p_lo != pred(hi)) until hi - lo <= BISECT_TOL. Returns (lo, hi, solves)."""
    n = 0
    while hi - lo > BISECT_TOL:
        mid = 0.5 * (lo + hi)
        if pred(mid) == p_lo:
            lo = mid
        else:
            hi = mid
        n += 1
    return lo, hi, n


def break_evens(community, spec: SweepSpec, table: pd.DataFrame, models, f_base: float) -> pd.DataFrame:
    """Welfare break-evens and regime changes along the sweep, each bisected between the bracketing grid points."""
    cache: dict = {}

    def summary(m: str, v: float) -> dict:
        key = (m, round(v, 12))
        if key not in cache:
            cache[key] = solve(community, _config(m, spec, v, f_base)).summary
        return cache[key]

    tests = []   # (model, event name, grid series, predicate on a fresh value, labels for False->True / True->False)
    for m in sorted(set(models) - {"R"}):
        d = table[table["model"] == m].sort_values("value")
        tests.append((m, "value_vs_R = 0 (signing pays)", d["value_vs_R"].to_numpy() >= 0,
                      lambda v, m=m: summary("R", v)["total_cost"] - summary(m, v)["total_cost"] >= 0,
                      ("starts paying", "stops paying")))
        tests.append((m, "meets the cap (energy above cap <= 1e-4 kWh)", d["energy_above_cap"].to_numpy() <= COMPLY_TOL_KWH,
                      lambda v, m=m: summary(m, v)["energy_above_cap"] <= COMPLY_TOL_KWH, ("starts", "stops")))
        tests.append((m, "cap physically meetable (min possible excess = 0)",
                      d["min_possible_excess"].to_numpy() <= COMPLY_TOL_KWH,
                      lambda v, m=m: min_possible_excess(community, _config(m, spec, v, f_base)) <= COMPLY_TOL_KWH,
                      ("starts", "stops")))
        if m == "C":
            tests.append((m, "shared cap slack (congestion rent = 0)", d["congestion_rent"].to_numpy() <= 1e-6,
                          lambda v: summary("C", v)["congestion_rent"] <= 1e-6, ("starts", "stops")))

    out = []
    x = np.sort(table["value"].unique())
    for m, event, flags, pred, labels in tests:
        changes = [k for k in range(len(x) - 1) if flags[k] != flags[k + 1]]
        if not changes:
            out.append(dict(model=m, event=event, value=np.nan, lower=np.nan, upper=np.nan, holds_at=np.nan,
                            fails_at=np.nan, method="grid", direction="always" if flags.all() else "never"))
            continue
        for k in changes:
            p_lo = bool(flags[k])
            lo, hi, n = _bisect(pred, float(x[k]), float(x[k + 1]), p_lo)
            # value is the bracket midpoint (approximate). holds_at / fails_at are the solved endpoints on either
            # side: the condition is verified true at holds_at and false at fails_at (monotone inside the bracket).
            out.append(dict(model=m, event=event, value=0.5 * (lo + hi), lower=lo, upper=hi,
                            holds_at=lo if p_lo else hi, fails_at=hi if p_lo else lo,
                            method=f"bisection on fresh solves, {n} steps, tol {BISECT_TOL:g} (monotone in bracket); "
                                   f"value = approximate midpoint",
                            direction=labels[0] if not p_lo else labels[1]))
    return pd.DataFrame(out, columns=["model", "event", "value", "lower", "upper", "holds_at", "fails_at", "method",
                                      "direction"])
