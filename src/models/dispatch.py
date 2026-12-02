
"""The community model of Question 1: R, I and C as one linear program, chosen by a DispatchConfig.

    result = solve(community, "C")
    result.summary["total_cost"], result.members, result.hourly

Every model maximises the community's welfare: minus the members' local costs (discomfort and PV) minus the grid bill
paid at the meters. Payments between members and the manager are transfers inside the community, so they do not
appear in the objective.

Grid bill of one meter in hour t, with import = below_cap + excess:
    energy price * (import - export) + discounted import tariff * below_cap + discounted export tariff * export
    + penalty * excess
Without a cap, below_cap is the whole import and excess is zero.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from src.models.config import CAP_BINDING_TOL_KW, CAP_TOL_KW, CONFIGS, DT, DispatchConfig
from src.models.member import MemberModel


@dataclass
class DispatchResult:
    """Solved model: one table per member, one per hour, one per (member, hour), and community totals."""

    config: DispatchConfig
    members: pd.DataFrame
    hourly: pd.DataFrame
    member_hourly: pd.DataFrame
    summary: dict[str, Any]
    model: gp.Model = field(repr=False)

    @property
    def name(self) -> str:
        return self.config.name

    def save(self, folder: Path | str) -> list[Path]:
        """Write summary.csv, members.csv, hourly.csv and member_hourly.csv (the dispatch of every member in every
        hour; for dynamic pricing also the column "indifferent"). With individual contracts, members.csv and
        member_hourly.csv also hold each member's own cap and its import above it."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        paths = [folder / "summary.csv", folder / "members.csv", folder / "hourly.csv", folder / "member_hourly.csv"]
        pd.Series(self.summary, name="value").to_csv(paths[0], header=True)
        self.members.to_csv(paths[1])
        self.hourly.to_csv(paths[2])
        self.member_hourly.to_csv(paths[3], index=False)
        return paths


class _Meter:
    """Import and export variables of one meter. With a cap, the import is split into a part below the cap and an
    excess part that pays the penalty."""

    def __init__(self, m: gp.Model, prefix: str, T: range, cap: np.ndarray | None):
        self.imp = m.addVars(T, lb=0, name=f"{prefix}_import")
        self.exp = m.addVars(T, lb=0, name=f"{prefix}_export")
        self.cap = cap
        if cap is None:
            self.below, self.excess, self.con_cap = self.imp, {t: 0.0 for t in T}, None
        else:
            self.below = m.addVars(T, lb=0, name=f"{prefix}_below_cap")
            self.excess = m.addVars(T, lb=0, name=f"{prefix}_excess")
            m.addConstrs((self.imp[t] == self.below[t] + self.excess[t] for t in T), name=f"{prefix}_import_split")
            self.con_cap = m.addConstrs((self.below[t] <= cap[t] for t in T), name=f"{prefix}_cap")

    def tariff_cost(self, t: int, tau_imp: float, tau_exp: float, alpha: float):
        """Tariffs on the import below the cap and on the export, plus the penalty on the excess."""
        return tau_imp * self.below[t] + tau_exp * self.exp[t] + alpha * self.excess[t]


class CommunityDispatch:
    """Builds and solves one configuration (R, I, C or a variant)."""

    def __init__(self, community, config: DispatchConfig | str, verbose: bool = False):
        self.community = community
        self.config = CONFIGS[config] if isinstance(config, str) else config
        self.verbose = verbose
        self.members: dict[str, MemberModel] = {}
        self.member_meters: dict[str, _Meter] = {}
        self.shared: _Meter | None = None
        self.con: dict[str, Any] = {}
        self.grid_cost_member: dict[str, Any] = {}

    # ------------------------------------------------------------------ model
    def build(self) -> "CommunityDispatch":
        cfg, com = self.config, self.community
        contract = com.contract
        self.T = T = range(com.members[0].n_hours)
        self.beta = cfg.resolved_beta(contract)
        self.alpha = cfg.resolved_alpha(contract)
        self.tau_imp = (1 - self.beta) * com.import_tariff
        self.tau_exp = (1 - self.beta) * com.export_tariff
        self.cap_profile = np.asarray(contract.capacity_limit_kW, dtype=float) * cfg.cap_scale
        if cfg.cap != "none" and self.alpha <= self.tau_imp:
            # Otherwise importing above the cap would be cheaper than below it, and the soft cap would not work.
            raise ValueError(f"{cfg.name}: the penalty {self.alpha} must exceed the import tariff {self.tau_imp}")

        self.m = m = gp.Model(f"dispatch_{cfg.name}")
        m.setParam("OutputFlag", int(self.verbose))
        for data in com.members:
            self.members[data.consumer_id] = MemberModel(m, data).build()

        if cfg.member_flows:   # every member has its own import and export
            for n, member in self.members.items():
                cap_n = (np.asarray(contract.individual_capacity_limit_kW[n], dtype=float) * cfg.cap_scale
                         if cfg.cap == "individual" else None)
                self.member_meters[n] = meter = _Meter(m, n, T, cap_n)
                m.addConstrs((meter.imp[t] - meter.exp[t] == member.net_load[t] for t in T), name=f"{n}_balance")

        if cfg.metering == "shared":   # the connection point. The dual of this balance is C's internal price
            self.shared = _Meter(m, "community", T, self.cap_profile if cfg.cap == "community" else None)
            self.con["balance"] = m.addConstrs(
                (DT * (gp.quicksum(mem.net_load[t] for mem in self.members.values())
                       - self.shared.imp[t] + self.shared.exp[t]) == 0 for t in T), name="community_balance")

        self.grid_bill = self._grid_bill()
        self.local_cost = gp.quicksum(mem.local_cost for mem in self.members.values())
        m.setObjective(-self.local_cost - self.grid_bill, GRB.MAXIMIZE)
        return self

    def _grid_bill(self):
        """What the community pays the market and the DSO over the day (energy, tariffs and penalties)."""
        cfg, p, T = self.config, self.community.energy_price, self.T
        terms = (self.tau_imp, self.tau_exp, self.alpha)
        if cfg.metering == "individual":
            for n, meter in self.member_meters.items():
                self.grid_cost_member[n] = gp.quicksum(
                    DT * (p[t] * (meter.imp[t] - meter.exp[t]) + meter.tariff_cost(t, *terms)) for t in T)
            return gp.quicksum(self.grid_cost_member.values())
        energy = gp.quicksum(DT * p[t] * (self.shared.imp[t] - self.shared.exp[t]) for t in T)
        if cfg.tariffs_on == "shared":
            return energy + gp.quicksum(DT * self.shared.tariff_cost(t, *terms) for t in T)
        member_tariffs = gp.quicksum(DT * meter.tariff_cost(t, *terms) for meter in self.member_meters.values()
                                     for t in T)
        penalty = gp.quicksum(DT * self.alpha * self.shared.excess[t] for t in T) if self.shared.cap is not None else 0
        return energy + member_tariffs + penalty

    def solve(self) -> DispatchResult:
        self.m.optimize()
        if self.m.Status != GRB.OPTIMAL:
            raise RuntimeError(f"Model {self.config.name} failed: Gurobi status {self.m.Status}")
        return self._extract()

    # ------------------------------------------------------------------ prices read from the solved model
    def _settlement_prices(self) -> np.ndarray:
        """C's internal price in every hour: the dual of the community energy balance."""
        return np.array([self.con["balance"][t].Pi for t in self.T])

    def _cap_values(self) -> np.ndarray:
        """Value of one more kW of cap in every hour: the dual of the cap constraint."""
        return np.array([self.shared.con_cap[t].Pi for t in self.T])

    # ------------------------------------------------------------------ results
    def _extract(self) -> DispatchResult:
        prices = self._settlement_prices() if self.config.metering == "shared" else None
        members, member_hourly = self._member_tables(prices)
        hourly = self._hourly_table(member_hourly, prices)
        summary = self._summary(members, member_hourly, hourly)
        return DispatchResult(self.config, members, hourly, member_hourly, summary, self.m)

    def _member_tables(self, prices: np.ndarray | None) -> tuple[pd.DataFrame, pd.DataFrame]:
        """One row per member with its daily totals, and one row per member and hour with its dispatch."""
        rows, hourly_tables = [], []
        for data in self.community.members:
            n = data.consumer_id
            member = self.members[n]
            hours = self._member_hours(data, member)
            hourly_tables.append(hours)

            row = {
                "member": n,
                "archetype": data.archetype,                       # slope class and assets, e.g. "L3+PV"
                "slope": data.linear_disutility,                   # discomfort cost, DKK per kWh of deviation
                "load": DT * hours["load"].sum(),                  # energy consumed over the day, kWh
                "pv": DT * hours["pv"].sum(),                      # PV energy produced, kWh
                "import": DT * hours["import"].sum(),              # energy taken from the grid, kWh
                "export": DT * hours["export"].sum(),              # energy fed into the grid, kWh
                "net_energy": DT * hours["net_load"].sum(),        # import minus export, kWh
                "load_deviation_kWh": DT * (hours["load"] - hours["reference"]).abs().sum(),   # load moved, kWh
                "discomfort_cost": DT * data.linear_disutility * hours["deviation"].sum(),   # DKK
                "pv_cost": DT * data.pv_marginal_cost * hours["pv"].sum(),                   # DKK
                "local_cost": member.local_cost.getValue(),        # discomfort cost + PV cost, DKK
            }
            if prices is None:
                # Own meter: the member pays its own grid bill.
                row["grid_cost"] = self.grid_cost_member[n].getValue()
                row["total_cost"] = row["local_cost"] + row["grid_cost"]
            else:
                # Behind the shared meter: the member pays the internal price on its net load.
                row["internal_payment"] = float(DT * (prices * hours["net_load"]).sum())
                row["total_cost"] = row["local_cost"] + row["internal_payment"]
            if "cap" in hours:
                # Individual contract: the member's import against its own cap.
                row["cap_kW"] = hours["cap"].max()                                      # constant over the day
                row["hours_above_cap"] = int((hours["above_cap"] > CAP_TOL_KW).sum())
                row["energy_above_cap"] = DT * hours["above_cap"].sum()                 # kWh
            rows.append(row)
        return pd.DataFrame(rows).set_index("member"), pd.concat(hourly_tables, ignore_index=True)

    def _member_hours(self, data, member: MemberModel) -> pd.DataFrame:
        """The solved dispatch of one member in every hour (kWh per hour)."""
        T, var = self.T, member.var

        def values(name: str, first_hour: int = 0) -> np.ndarray:
            """Solved values of one variable over the day; zeros if the member does not have that appliance."""
            if name not in var:
                return np.zeros(len(T))
            return np.array([var[name][t + first_hour].X for t in T])

        net_load = np.array([member.net_load[t].getValue() for t in T])
        meter = self.member_meters.get(data.consumer_id)
        if meter is not None:
            imports = np.array([meter.imp[t].X for t in T])
            exports = np.array([meter.exp[t].X for t in T])
        else:
            # Behind the shared meter the member has no meter: its import and export are the two signs of its net load.
            imports = np.maximum(net_load, 0.0)
            exports = np.maximum(-net_load, 0.0)
        hours = pd.DataFrame({
            "member": data.consumer_id,
            "slope": data.linear_disutility,                # discomfort cost, DKK per kWh of deviation
            "hour": list(T),
            "load": values("load"),                         # consumption
            "reference": data.reference_load,               # preferred consumption
            "deviation": values("abs_deviation"),           # |load - reference|
            "pv": values("pv"),                             # PV production
            "charge": values("battery_chg"),                # energy put into the battery
            "discharge": values("battery_dis"),             # energy taken out of the battery
            "soc_end": values("battery_soc", first_hour=1), # energy stored at the end of the hour (kWh)
            "net_load": net_load,                           # load + charge - PV - discharge
            "import": imports,
            "export": exports,
        })
        if meter is not None and meter.cap is not None:   # individual contract: the member has its own cap
            hours["cap"] = meter.cap                                       # kW
            hours["above_cap"] = np.maximum(imports - meter.cap, 0.0)      # import above the member's own cap, kW
        return hours

    def _hourly_table(self, member_hourly: pd.DataFrame, prices: np.ndarray | None) -> pd.DataFrame:
        """Flows at the point the DSO meters (the connection point, or the sum of the members' meters)."""
        T = self.T
        if self.shared is not None:
            imports = np.array([self.shared.imp[t].X for t in T])
            exports = np.array([self.shared.exp[t].X for t in T])
        else:
            imports = member_hourly.groupby("hour")["import"].sum().to_numpy()
            exports = member_hourly.groupby("hour")["export"].sum().to_numpy()
        hourly = pd.DataFrame({
            "price": np.asarray(self.community.energy_price, dtype=float),   # day-ahead price, DKK/kWh
            "cap": self.cap_profile,                                         # kW
            "import": imports,                                               # kW
            "export": exports,                                               # kW
            "above_cap": np.maximum(imports - self.cap_profile, 0.0),        # import above the cap, kW
        }, index=pd.Index(list(T), name="hour"))
        if prices is not None:
            hourly["internal_price"] = prices
        if self.shared is not None and self.shared.con_cap is not None:
            hourly["excess"] = [self.shared.excess[t].X for t in T]
            cap_values = self._cap_values()
            if cap_values is not None:
                hourly["cap_dual"] = cap_values
        if prices is not None and self.config.tariffs_on == "shared":
            # The manager's earnings in every hour (DKK): what the members pay for their net load (the members' net
            # loads add up to the net import), minus the grid bill at the connection point (energy, tariffs, penalty).
            terms = (self.tau_imp, self.tau_exp, self.alpha)
            hourly["payments"] = DT * prices * (imports - exports)
            hourly["grid_bill"] = [DT * (hourly["price"].iloc[t] * (imports[t] - exports[t])
                                         + self.shared.tariff_cost(t, *terms).getValue()) for t in T]
            hourly["manager_earnings"] = hourly["payments"] - hourly["grid_bill"]
        return hourly

    def _summary(self, members: pd.DataFrame, member_hourly: pd.DataFrame, hourly: pd.DataFrame) -> dict:
        """Community totals from the community's and the DSO's point of view."""
        cfg, T, cap = self.config, self.T, self.cap_profile
        imports = hourly["import"].to_numpy()
        exports = hourly["export"].to_numpy()
        above_cap = hourly["above_cap"].to_numpy()
        grid_bill = float(self.grid_bill.getValue())
        local_cost = float(self.local_cost.getValue())
        energy_cost = float(DT * (hourly["price"] * (imports - exports)).sum())
        penalised_excess = self._penalised_excess()
        penalty_cost = self.alpha * penalised_excess

        summary = {
            # Model and contract terms
            "model": cfg.name,
            "beta": self.beta,                  # tariff discount
            "alpha": self.alpha,                # penalty, DKK per kWh imported above the cap
            "cap_scale": cfg.cap_scale,         # factor on the cap of the contract file
            "cap_kW": float(cap.max()),         # the cap (constant over the day)
            "tau_imp": self.tau_imp,            # import tariff after the discount, DKK/kWh
            "tau_exp": self.tau_exp,            # export tariff after the discount, DKK/kWh

            # Community point of view (DKK)
            "total_cost": local_cost + grid_bill,                   # minus the welfare that the model maximises
            "local_cost": local_cost,                               # discomfort and PV costs of all members
            "grid_bill": grid_bill,                                 # energy + tariffs + penalties at the meters
            "energy_cost": energy_cost,                             # day-ahead price times the net import
            "tariff_cost": grid_bill - energy_cost - penalty_cost,  # import and export tariffs
            "penalty_cost": penalty_cost,                           # penalties for import above the cap
            "penalised_excess_kWh": penalised_excess,               # import that pays the penalty

            # DSO point of view: flows at the meters the DSO reads
            "daily_import": float(DT * imports.sum()),                          # kWh
            "daily_export": float(DT * exports.sum()),                          # kWh
            "peak_import": float(imports.max()),                                # kW
            "hours_above_cap": int((above_cap > CAP_TOL_KW).sum()),
            "energy_above_cap": float(DT * above_cap.sum()),                    # kWh
            "max_exceedance": float(above_cap.max()),                           # kW
            "hours_at_or_above_community_cap": int((imports >= cap - CAP_TOL_KW).sum()),

            # Flexibility: how far the loads moved from their reference profiles (kWh), in total and per slope class
            "load_deviation_kWh": float(DT * (member_hourly["load"] - member_hourly["reference"]).abs().sum()),
            **self._deviation_by_slope(member_hourly),

            # Solver
            "solve_time_s": self.m.Runtime,
            "n_vars": self.m.NumVars,
            "n_constrs": self.m.NumConstrs,
        }

        # Hours in which the import below the cap is at the cap
        if self.shared is not None and self.shared.con_cap is not None:
            summary["hours_shared_cap_binding"] = int(sum(self.shared.below[t].X >= cap[t] - CAP_BINDING_TOL_KW for t in T))
        if cfg.cap == "individual":
            at_cap = np.array([[mt.below[t].X >= mt.cap[t] - CAP_BINDING_TOL_KW for t in T] for mt in self.member_meters.values()])
            summary["member_hours_individual_cap_binding"] = int(at_cap.sum())
            summary["hours_any_individual_cap_binding"] = int(at_cap.any(axis=0).sum())

        # Settlement behind the shared meter: what the members pay the manager, and what the manager keeps
        if "internal_payment" in members:
            summary["payments"] = float(members["internal_payment"].sum())
            summary["manager_budget"] = summary["payments"] - grid_bill
        if "cap_dual" in hourly:
            # In C the manager keeps exactly the value of the cap: the sum over hours of cap times cap value.
            summary["congestion_rent"] = float(DT * (hourly["cap"] * hourly["cap_dual"].abs()).sum())
        return summary

    @staticmethod
    def _deviation_by_slope(member_hourly: pd.DataFrame) -> dict[str, float]:
        """How far the loads of each slope class moved from their reference profiles over the day (kWh), e.g.
        load_deviation_kWh_slope_0.25. Along a sweep it shows which classes shift, and in which order."""
        deviation = DT * (member_hourly["load"] - member_hourly["reference"]).abs()
        by_slope = deviation.groupby(member_hourly["slope"]).sum()
        return {f"load_deviation_kWh_slope_{slope:g}": float(kwh) for slope, kwh in by_slope.items()}

    def _penalised_excess(self) -> float:
        """Energy imported above the cap over the day (kWh), at the meters that have a cap."""
        if self.shared is not None and self.shared.cap is not None:
            capped_meters = [self.shared]
        else:
            capped_meters = [meter for meter in self.member_meters.values() if meter.cap is not None]
        return float(sum(DT * meter.excess[t].X for meter in capped_meters for t in self.T))


def solve(community, config: DispatchConfig | str, verbose: bool = False) -> DispatchResult:
    """Build and solve one configuration."""
    return CommunityDispatch(community, config, verbose=verbose).build().solve()
