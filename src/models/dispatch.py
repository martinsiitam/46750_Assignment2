"""Community dispatch models of Question 1 (R, I, C) as one parametrized gurobipy model.

    result = CommunityDispatch(community, CONFIGS["C"]).build().solve()
    result.summary["total_cost"], result.members, result.hourly

The arrangement (metering, contract, tariffs, cap) is set by a ``DispatchConfig`` (src/models/config.py).
Every model maximizes the total surplus = -(local costs + grid bill). Internal payments of a shared meter are
transfers, so they are not part of the objective. The members' appliance constraints come from ``MemberModel``.

Grid bill on one meter with import i = u + v (below cap u <= cap, excess v) and export e:
    p_t (i - e) + (1 - beta) tau_imp u + (1 - beta) tau_exp e + alpha v
Without a cap, u = i and v = 0. When tariffs are charged on member flows (tariffs_on="member") the tariff terms
use the members' own i_n, u_n, e_n, and the energy term uses the metered flow.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from src.models.config import CONFIGS, DispatchConfig, check_contract_terms
from src.models.member import MemberModel

DT = 1.0  # one-hour time steps
TOL = 1e-6          # solver precision: constraint tightness and accounting identities
CAP_TOL_KW = 1e-4   # reporting tolerance for import vs cap (exceedance hours, at-cap hours); also used by the plots


@dataclass
class DispatchResult:
    """Solved dispatch of one configuration: per-member, hourly and community-level results."""

    config: DispatchConfig
    members: pd.DataFrame                 # one row per member (daily totals and costs)
    hourly: pd.DataFrame                  # one row per hour (aggregate flows, cap, prices, duals)
    member_hourly: pd.DataFrame           # one row per (member, hour): dispatch of every appliance
    summary: dict[str, Any]               # community-level metrics
    model: gp.Model = field(repr=False)   # solved gurobipy model (for further inspection)

    @property
    def name(self) -> str:
        return self.config.name

    def save(self, folder: Path | str, tag: str = "q1") -> list[Path]:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        stem = f"{tag}_{self.config.name}".replace("^", "").replace(",", "_")
        paths = [folder / f"{stem}_members.csv", folder / f"{stem}_hourly.csv",
                 folder / f"{stem}_member_hourly.csv", folder / f"{stem}_summary.csv"]
        self.members.to_csv(paths[0])
        self.hourly.to_csv(paths[1])
        self.member_hourly.to_csv(paths[2], index=False)
        pd.Series(self.summary, name="value").to_csv(paths[3], header=True)
        return paths


class _Meter:
    """Import/export variables of one meter, with the optional below-cap/excess split."""

    def __init__(self, m: gp.Model, prefix: str, T: range, cap: np.ndarray | None):
        self.imp = m.addVars(T, lb=0, name=f"{prefix}_import")
        self.exp = m.addVars(T, lb=0, name=f"{prefix}_export")
        self.cap = cap
        if cap is None:
            self.below, self.excess, self.con_split, self.con_cap = self.imp, {t: 0.0 for t in T}, None, None
        else:
            self.below = m.addVars(T, lb=0, name=f"{prefix}_below_cap")
            self.excess = m.addVars(T, lb=0, name=f"{prefix}_excess")
            self.con_split = m.addConstrs((self.imp[t] == self.below[t] + self.excess[t] for t in T),
                                          name=f"{prefix}_import_split")
            self.con_cap = m.addConstrs((self.below[t] <= cap[t] for t in T), name=f"{prefix}_cap")

    def tariff_cost(self, t: int, tau_imp: float, tau_exp: float, alpha: float):
        """Tariffs on the below-cap import and the export, plus the penalty on the excess."""
        return tau_imp * self.below[t] + tau_exp * self.exp[t] + alpha * self.excess[t]


class CommunityDispatch:
    """R, I, C and their variants as one model, selected by a DispatchConfig."""

    def __init__(self, community, config: DispatchConfig | str, verbose: bool = False):
        self.community = community
        self.config = CONFIGS[config] if isinstance(config, str) else config
        self.verbose = verbose
        self.members: dict[str, MemberModel] = {}
        self.member_meters: dict[str, _Meter] = {}
        self.shared: _Meter | None = None
        self.con: dict[str, Any] = {}
        self.grid_cost_member: dict[str, Any] = {}

    # ------------------------------------------------------------------ build
    def build(self) -> "CommunityDispatch":
        cfg, com = self.config, self.community
        contract = com.contract
        self.T = T = range(com.members[0].n_hours)

        self.beta = cfg.resolved_beta(contract)
        self.alpha = cfg.resolved_alpha(contract)
        self.tau_imp = (1 - self.beta) * com.import_tariff
        self.tau_exp = (1 - self.beta) * com.export_tariff
        self.cap_profile = np.asarray(contract.capacity_limit_kW, dtype=float) * cfg.cap_scale
        # Validate the RESOLVED terms (config overrides or the loaded, mutable community.contract) before any model
        caps = [("community cap", self.cap_profile)]
        if cfg.cap == "individual":
            caps += [(f"individual cap of {n}", np.asarray(contract.individual_capacity_limit_kW[n], dtype=float))
                     for n in com.member_ids]
        check_contract_terms(cfg.name, beta=self.beta, alpha=self.alpha, caps=caps, tau_imp=self.tau_imp,
                             cap_active=cfg.cap != "none")
        # Table 11(a): a changed member mix needs its own R, cap (f E^R / 24) and shares. The loader only prepares the
        # base community; anything else carries the base cap and placeholder shares, so contract models refuse it.
        # R (no contract) stays allowed: it is what a recalibration would be computed from.
        if cfg.contract != "none" and (contract.share_rule != "energy_net"
                                       or set(contract.share) != set(com.member_ids)):
            raise ValueError(
                f"{cfg.name}: the contract is not prepared for this member mix (share rule '{contract.share_rule}', "
                f"{len(contract.share)} shares for {len(com.member_ids)} members). The cap and the shares are "
                f"base-community placeholders; recompute E^R, the cap and the shares from this mix's R "
                f"(assignment Table 11a) before running I or C.")

        self.m = m = gp.Model(f"dispatch_{cfg.name}")
        m.setParam("OutputFlag", int(self.verbose))

        for data in com.members:
            self.members[data.consumer_id] = MemberModel(m, data).build()

        # Members' own meters (own contract, or tariffs on member flows)
        if cfg.member_flows:
            self.con["member_balance"] = {}
            for n, member in self.members.items():
                cap_n = (np.asarray(contract.individual_capacity_limit_kW[n], dtype=float) * cfg.cap_scale
                         if cfg.cap == "individual" else None)
                meter = _Meter(m, n, T, cap_n)
                self.member_meters[n] = meter
                self.con["member_balance"][n] = m.addConstrs(
                    (meter.imp[t] - meter.exp[t] == member.net_load[t] for t in T), name=f"{n}_balance")

        # Shared connection point and internal balance (its dual is the internal price)
        if cfg.metering == "shared":
            self.shared = _Meter(m, "community", T, self.cap_profile if cfg.cap == "community" else None)
            self.con["balance"] = m.addConstrs(
                (DT * (gp.quicksum(mem.net_load[t] for mem in self.members.values())
                       - self.shared.imp[t] + self.shared.exp[t]) == 0 for t in T), name="community_balance")

        # Grid bill
        p = com.energy_price
        if cfg.metering == "individual":
            for n, meter in self.member_meters.items():
                self.grid_cost_member[n] = gp.quicksum(
                    DT * (p[t] * (meter.imp[t] - meter.exp[t]) + meter.tariff_cost(t, self.tau_imp, self.tau_exp, self.alpha))
                    for t in T)
            self.grid_bill = gp.quicksum(self.grid_cost_member.values())
        else:
            energy = gp.quicksum(DT * p[t] * (self.shared.imp[t] - self.shared.exp[t]) for t in T)
            if cfg.tariffs_on == "shared":
                tariffs = gp.quicksum(DT * self.shared.tariff_cost(t, self.tau_imp, self.tau_exp, self.alpha) for t in T)
            else:
                tariffs = gp.quicksum(DT * meter.tariff_cost(t, self.tau_imp, self.tau_exp, self.alpha)
                                      for meter in self.member_meters.values() for t in T)
                if self.shared.cap is not None:
                    tariffs += gp.quicksum(DT * self.alpha * self.shared.excess[t] for t in T)
            self.grid_bill = energy + tariffs

        self.local_cost = gp.quicksum(mem.local_cost for mem in self.members.values())
        m.setObjective(-self.local_cost - self.grid_bill, GRB.MAXIMIZE)
        return self

    # ------------------------------------------------------------------ solve
    def solve(self) -> DispatchResult:
        self.m.optimize()
        if self.m.Status != GRB.OPTIMAL:
            raise RuntimeError(f"Model {self.config.name} failed: Gurobi status {self.m.Status}")
        self.objective_value = self.m.ObjVal          # the welfare optimum (reported), before any tie-break
        # Settlement prices and cap values are duals of the ECONOMIC problem: read them now, before a tie-break stage
        # replaces the objective (a second-stage LP has its own, meaningless duals). Any welfare-optimal schedule is
        # complementary with these duals, so they remain valid for the selected schedule.
        self.primary_duals = {}
        if "balance" in self.con:
            self.primary_duals["balance"] = np.array([self.con["balance"][t].Pi for t in self.T])
        if self.shared is not None and self.shared.con_cap is not None:
            self.primary_duals["cap"] = np.array([self.shared.con_cap[t].Pi for t in self.T])
        if self.config.tie_break == "min_exceedance":
            self._second_stage(self._energy_above_cap_expr(), "min_exceedance")
        elif self.config.tie_break == "min_gross_exchange":
            self._second_stage(self._gross_exchange_expr(), "min_gross_exchange")
        return self._extract()

    def _metered_import(self) -> dict:
        if self.shared is not None:
            return {t: self.shared.imp[t] for t in self.T}
        return {t: gp.quicksum(mt.imp[t] for mt in self.member_meters.values()) for t in self.T}

    def _energy_above_cap_expr(self):
        """sum_t max(import_t - cap_t, 0) at the DSO meter, linearised with auxiliary variables."""
        imp = self._metered_import()
        above = self.m.addVars(self.T, lb=0.0, name="tie_break_above_cap")
        self.m.addConstrs((above[t] >= imp[t] - self.cap_profile[t] for t in self.T), name="tie_break_above_def")
        return above.sum()

    def _gross_exchange_expr(self):
        """Gross import + export over every meter (shared and members'): removes zero-cost cancelling flows."""
        meters = ([self.shared] if self.shared is not None else []) + list(self.member_meters.values())
        return gp.quicksum(mt.imp[t] + mt.exp[t] for mt in meters for t in self.T)

    def _second_stage(self, objective, label: str) -> None:
        """Keep the welfare optimum and pick, among the optimal schedules, the one minimising `objective` (D13, D14)."""
        m, z = self.m, self.objective_value
        m.addLConstr(-self.local_cost - self.grid_bill >= z - (1e-9 * abs(z) + 1e-7), name=f"{label}_optimal_face")
        m.setObjective(objective, GRB.MINIMIZE)
        m.optimize()
        if m.Status != GRB.OPTIMAL:
            raise RuntimeError(f"Model {self.config.name}: tie-break stage {label} failed, Gurobi status {m.Status}")

    def _extract(self) -> DispatchResult:
        cfg, com, T = self.config, self.community, self.T
        p = np.asarray(com.energy_price, dtype=float)
        shared = cfg.metering == "shared"
        prices = self.primary_duals["balance"] if shared else None

        # ---- per member and hour
        rows, member_rows = [], []
        for data in com.members:
            n, mem = data.consumer_id, self.members[data.consumer_id]
            v = mem.var
            net = np.array([mem.net_load[t].getValue() for t in T])
            load = np.array([v["load"][t].X for t in T])
            pv = np.array([v["pv"][t].X for t in T])
            chg = np.array([v["battery_chg"][t].X for t in T]) if "battery_chg" in v else np.zeros(len(T))
            dis = np.array([v["battery_dis"][t].X for t in T]) if "battery_dis" in v else np.zeros(len(T))
            soc = np.array([v["battery_soc"][t + 1].X for t in T]) if "battery_soc" in v else np.zeros(len(T))
            meter = self.member_meters.get(n)
            imp = np.array([meter.imp[t].X for t in T]) if meter else np.maximum(net, 0.0)
            exp = np.array([meter.exp[t].X for t in T]) if meter else np.maximum(-net, 0.0)
            for t in T:
                member_rows.append(dict(member=n, hour=t, load=load[t], reference=data.reference_load[t], pv=pv[t],
                                        charge=chg[t], discharge=dis[t], soc_end=soc[t], net_load=net[t],
                                        import_=imp[t], export=exp[t]))
            local = mem.local_cost.getValue()
            z = np.array([v["abs_deviation"][t].X for t in T])
            row = dict(member=n, archetype=data.archetype, slope=data.linear_disutility,
                       load=DT * load.sum(), pv=DT * pv.sum(), import_=DT * imp.sum(), export=DT * exp.sum(),
                       net_energy=DT * net.sum(), local_cost=local,
                       discomfort_cost=float(DT * data.linear_disutility * z.sum()),
                       pv_cost=float(DT * data.pv_marginal_cost * pv.sum()))
            if shared:
                row["internal_payment"] = float(DT * (prices * net).sum())
                row["total_cost"] = local + row["internal_payment"]
            else:
                row["grid_cost"] = self.grid_cost_member[n].getValue()
                row["total_cost"] = local + row["grid_cost"]
            rows.append(row)
        members = pd.DataFrame(rows).set_index("member")
        member_hourly = pd.DataFrame(member_rows).rename(columns={"import_": "import"})
        members = members.rename(columns={"import_": "import"})

        # ---- hourly aggregate at the point the DSO meters (the connection point / the sum of own meters)
        if shared:
            grid_imp = np.array([self.shared.imp[t].X for t in T])
            grid_exp = np.array([self.shared.exp[t].X for t in T])
        else:
            grid_imp = member_hourly.groupby("hour")["import"].sum().to_numpy()
            grid_exp = member_hourly.groupby("hour")["export"].sum().to_numpy()
        cap = self.cap_profile
        exceed = np.maximum(grid_imp - cap, 0.0)
        hourly = pd.DataFrame({"price": p, "cap": cap, "import": grid_imp, "export": grid_exp,
                               "above_cap": exceed}, index=pd.Index(list(T), name="hour"))
        if cfg.member_flows:
            hourly["member_gross_import"] = member_hourly.groupby("hour")["import"].sum().to_numpy()
        if shared:
            hourly["internal_price"] = prices
        if self.shared is not None and self.shared.con_cap is not None:
            hourly["cap_dual"] = self.primary_duals["cap"]
            hourly["excess"] = [self.shared.excess[t].X for t in T]

        # ---- community summary
        local_total = float(members["local_cost"].sum())
        grid_bill = float(self.grid_bill.getValue())
        summary = dict(
            model=cfg.name, beta=self.beta, alpha=self.alpha, cap_scale=cfg.cap_scale, cap_kW=float(cap.max()),
            tau_imp=self.tau_imp, tau_exp=self.tau_exp,
            total_cost=-self.objective_value, local_cost=local_total, grid_bill=grid_bill,
            daily_import=float(DT * grid_imp.sum()), daily_export=float(DT * grid_exp.sum()),
            peak_import=float(grid_imp.max()), hours_above_cap=int((exceed > CAP_TOL_KW).sum()),
            energy_above_cap=float(DT * exceed.sum()), max_exceedance=float(exceed.max()),
            # Aggregate import at/above the community cap profile: a comparison for every model, NOT a constraint
            # status (R has no cap; I caps each member, not the aggregate).
            hours_at_or_above_community_cap=int((grid_imp >= cap - CAP_TOL_KW).sum()),
            solve_time_s=self.m.Runtime, n_vars=self.m.NumVars, n_constrs=self.m.NumConstrs,
        )
        # Constraint status: the below-cap allowance u <= cap is tight
        if self.shared is not None and self.shared.con_cap is not None:
            summary["hours_shared_cap_binding"] = int(sum(self.shared.below[t].X >= cap[t] - 1e-6 for t in T))
        if cfg.cap == "individual":
            tight = np.array([[meter.below[t].X >= meter.cap[t] - 1e-6 for t in T]
                              for meter in self.member_meters.values()])
            summary["member_hours_individual_cap_binding"] = int(tight.sum())
            summary["hours_any_individual_cap_binding"] = int(tight.any(axis=0).sum())
        # Grid-bill components (DSO view): energy at p_t on the metered net flow, penalties on excess, tariffs = rest
        capped = ([self.shared] if self.shared is not None and self.shared.cap is not None else
                  [mt for mt in self.member_meters.values() if mt.cap is not None])
        energy_cost = float(DT * (p * (grid_imp - grid_exp)).sum())
        penalty_cost = float(sum(DT * self.alpha * mt.excess[t].X for mt in capped for t in T))
        # Simultaneous import and export at the same meter in the same hour: zero at any optimum with a positive
        # import/export tariff spread; only a zero-spread endpoint (beta = 1) admits such cancelling flows (D14).
        meters = ([self.shared] if self.shared is not None else []) + list(self.member_meters.values())
        simultaneous = float(sum(DT * min(mt.imp[t].X, mt.exp[t].X) for mt in meters for t in T))
        summary.update(energy_cost=energy_cost, penalty_cost=penalty_cost,
                       tariff_cost=grid_bill - energy_cost - penalty_cost,
                       penalised_excess_kWh=float(sum(DT * mt.excess[t].X for mt in capped for t in T)),
                       simultaneous_exchange_kWh=simultaneous,
                       load_deviation_kWh=float(DT * (member_hourly["load"] - member_hourly["reference"]).abs().sum()))
        if shared:
            payments = float(members["internal_payment"].sum())
            summary.update(payments=payments, manager_budget=payments - grid_bill)
            # Congestion rent: by complementary slackness the manager's surplus equals sum_t cap_t * mu_t (0 without cap)
            summary["congestion_rent"] = (float(DT * (hourly["cap"] * hourly["cap_dual"].abs()).sum())
                                          if "cap_dual" in hourly else 0.0)
            # Settlement check for every shared-tariff configuration (incl. tie-broken ones): budget = rent
            if cfg.tariffs_on == "shared":
                budget, rent = summary["manager_budget"], summary["congestion_rent"]
                if abs(budget - rent) > 1e-5 * max(1.0, abs(budget)):
                    raise ValueError(f"{cfg.name}: manager budget {budget:.6f} != congestion rent {rent:.6f}; "
                                     f"the settlement duals do not belong to the economic optimum")

        # ---- accounting identities (hard checks: a mismatch means a bug, not a result)
        if abs(local_total + grid_bill - summary["total_cost"]) > 1e-4:
            raise ValueError(f"{cfg.name}: local cost + grid bill does not equal the objective")
        if not shared and abs(members["total_cost"].sum() - summary["total_cost"]) > 1e-4:
            raise ValueError(f"{cfg.name}: member costs do not sum to the objective")

        return DispatchResult(cfg, members, hourly, member_hourly, summary, self.m)


def solve(community, config: DispatchConfig | str, verbose: bool = False) -> DispatchResult:
    """Build and solve one configuration."""
    return CommunityDispatch(community, config, verbose=verbose).build().solve()


# Thin wrappers with the names used in the report and the CLI
def solve_reference(community) -> DispatchResult:
    """Model R: no contract, full tariffs, own meters."""
    return solve(community, "R")


def solve_individual(community) -> DispatchResult:
    """Model I: individual contracts on own meters."""
    return solve(community, "I")


def solve_community(community) -> DispatchResult:
    """Model C: one community contract, central dispatch, dual settlement."""
    return solve(community, "C")
