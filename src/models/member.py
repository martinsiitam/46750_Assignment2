"""The appliances of one community member: flexible load, PV panel and battery.

Decision variables (one value per hour t, in kWh per hour = kW):
    load[t]           energy the member consumes.
    abs_deviation[t]  how far the load is from the member's preferred load: abs(load[t] - reference_load[t]).
    pv[t]             energy the PV panel produces (it can be curtailed if not worth it).
    battery_chg[t]    energy put into the battery; 
    battery_dis[t]    energy taken out of the battery.
    battery_soc[t]    energy stored in the battery at the start of hour t (t = 0 ... 24), in kWh.

Data of the member (attributes of InputData, see src/data_loader.py):
    reference_load[t]                  the load the member prefers when energy prices play no role.
    load_lower_kWh[t], load_upper_kWh[t]  the lowest and highest load allowed in hour t.
    min_daily_energy_kWh               the energy the member must consume over the day (its daily need).
    linear_disutility                  discomfort cost in DKK per kWh of deviation from the reference load.
    pv_available[t], pv_marginal_cost  PV energy available in hour t, and its cost in DKK per kWh produced.
    battery_* parameters               capacity, power limits, efficiencies and initial state of charge.

Derived quantities:
    net_load[t]   load + charging - PV - discharging: what the member takes from (> 0) or gives to (< 0) the grid.
    local_cost    discomfort cost plus PV cost over the day, in DKK. Energy and tariff costs are added elsewhere,
                  because they depend on how the member is billed (R, I, C or posted prices).
"""
import gurobipy as gp
from gurobipy import GRB

from src.data_loader import InputData
from src.models.config import DT


class MemberModel:
    def __init__(self, model: gp.Model, data: InputData):
        self.m = model
        self.data = data
        self.T = range(data.n_hours)
        self.var = {}
        self.con = {}
        self.net_load = {}
        self.local_cost = None

    def build(self) -> "MemberModel":
        m, d, T = self.m, self.data, self.T
        name = d.consumer_id

        load = m.addVars(T, lb=-GRB.INFINITY, name=f"{name}_load")
        pv = m.addVars(T, lb=0, name=f"{name}_pv")
        deviation = m.addVars(T, lb=0, name=f"{name}_abs_deviation")
        self.var.update(load=load, pv=pv, abs_deviation=deviation)

        # The load stays within its hourly limits, and the member consumes at least its daily need.
        self.con["load_lower"] = m.addConstrs((load[t] >= d.load_lower_kWh[t] for t in T), name=f"{name}_load_lower")
        self.con["load_upper"] = m.addConstrs((load[t] <= d.load_upper_kWh[t] for t in T), name=f"{name}_load_upper")
        self.con["daily_minimum"] = m.addLConstr(gp.quicksum(DT * load[t] for t in T) >= d.min_daily_energy_kWh,
                                                 name=f"{name}_daily_minimum")

        # The deviation is at least the load above the reference and at least the load below it. Because deviation
        # costs money, the solver keeps it at exactly |load - reference_load|.
        self.con["deviation_pos"] = m.addConstrs((deviation[t] >= load[t] - d.reference_load[t] for t in T),
                                                 name=f"{name}_deviation_pos")
        self.con["deviation_neg"] = m.addConstrs((deviation[t] >= d.reference_load[t] - load[t] for t in T),
                                                 name=f"{name}_deviation_neg")

        self.con["pv_upper"] = m.addConstrs((pv[t] <= d.pv_available[t] for t in T), name=f"{name}_pv_upper")

        if d.has_battery:
            chg = m.addVars(T, lb=0, ub=d.battery_max_charge_kW, name=f"{name}_battery_chg")
            dis = m.addVars(T, lb=0, ub=d.battery_max_discharge_kW, name=f"{name}_battery_dis")
            soc = m.addVars(range(d.n_hours + 1), lb=0, ub=d.battery_capacity_kWh, name=f"{name}_battery_soc")
            self.var.update(battery_chg=chg, battery_dis=dis, battery_soc=soc)
            self.con["soc_initial"] = m.addLConstr(soc[0] == d.battery_initial_soc_kWh, name=f"{name}_soc_initial")
            # Stored energy grows with charging (minus charging losses) and falls with discharging (plus losses).
            self.con["soc_dynamics"] = m.addConstrs(
                (soc[t + 1] == soc[t] + DT * (d.battery_charging_efficiency * chg[t]
                                              - dis[t] / d.battery_discharging_efficiency) for t in T),
                name=f"{name}_soc_dynamics")
            # The battery ends the day as full as it started, so it cannot be emptied for free at the end of the day.
            self.con["soc_terminal"] = m.addLConstr(soc[d.n_hours] == soc[0], name=f"{name}_soc_terminal")
        else:
            chg = dis = {t: 0 for t in T}

        # Members net load
        self.net_load = {t: load[t] + chg[t] - pv[t] - dis[t] for t in T}
        # Members local cost
        self.local_cost = gp.quicksum(DT * (d.linear_disutility * deviation[t] + d.pv_marginal_cost * pv[t]) for t in T)
        return self
