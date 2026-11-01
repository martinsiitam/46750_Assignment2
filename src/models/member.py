"""Physical appliance model for one community member."""

import gurobipy as gp
from gurobipy import GRB

from src.data_loader import InputData


class MemberModel:
    def __init__(self, model: gp.Model, data: InputData):
        self.m = model
        self.data = data
        self.T = range(data.n_hours)
        self.var = {}
        self.con = {}
        self.net_load = {}
        self.local_cost = None

    def build(self):
        m, d, T = self.m, self.data, self.T
        name = d.consumer_id
        dt = 1.0  # 1h

        # Decision variables
        load = m.addVars(T, lb=-GRB.INFINITY, name=f"{name}_load")
        pv = m.addVars(T, lb=0, name=f"{name}_pv")
        z = m.addVars(T, lb=0, name=f"{name}_abs_deviation")
        
        self.var.update(load=load, pv=pv, abs_deviation=z)

        # Load constraints
        self.con["load_lower"] = m.addConstrs((load[t] >= d.load_lower_kWh[t] for t in T),name=f"{name}_load_lower")
        self.con["load_upper"] = m.addConstrs((load[t] <= d.load_upper_kWh[t] for t in T),name=f"{name}_load_upper")
        self.con["daily_minimum"] = m.addLConstr(gp.quicksum(dt * load[t] for t in T) >= d.min_daily_energy_kWh, name=f"{name}_daily_minimum")

        # Linear discomfort
        self.con["deviation_pos"] = m.addConstrs((z[t] >= load[t] - d.reference_load[t] for t in T), name=f"{name}_deviation_pos")
        self.con["deviation_neg"] = m.addConstrs((z[t] >= d.reference_load[t] - load[t] for t in T), name=f"{name}_deviation_neg")

        # PV constraints
        self.con["pv_upper"] = m.addConstrs((pv[t] <= d.pv_available[t] for t in T), name=f"{name}_pv_upper")

        # Battery constraints (only if has battery)
        if d.has_battery:
            chg = m.addVars(T, lb=0, ub=d.battery_max_charge_kW, name=f"{name}_battery_chg")
            dis = m.addVars(T, lb=0, ub=d.battery_max_discharge_kW, name=f"{name}_battery_dis")
            soc = m.addVars(range(d.n_hours + 1), lb=0, ub=d.battery_capacity_kWh, name=f"{name}_battery_soc")
            self.var.update(battery_chg=chg, battery_dis=dis, battery_soc=soc)

            # Initial state of charge
            self.con["soc_initial"] = m.addLConstr(soc[0] == d.battery_initial_soc_kWh, name=f"{name}_soc_initial")

            # SOC dynamics
            self.con["soc_dynamics"] = m.addConstrs((soc[t + 1] == soc[t] + dt * (d.battery_charging_efficiency * chg[t] - dis[t] / d.battery_discharging_efficiency) for t in T), name=f"{name}_soc_dynamics")

            # Cyclic terminal condition
            self.con["soc_terminal"] = m.addLConstr(soc[d.n_hours] == soc[0], name=f"{name}_soc_terminal")

        else:
            chg = dis = {t: 0 for t in T}

        # Net electricity demand
        self.net_load = {t: load[t] + chg[t] - pv[t] - dis[t] for t in T}

        # Local operating cost
        self.local_cost = gp.quicksum(dt * (d.linear_disutility * z[t] + d.pv_marginal_cost * pv[t]) for t in T)
        return self