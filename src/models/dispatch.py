"""Optimization models for community dispatch."""

import gurobipy as gp
from gurobipy import GRB

from src.data_loader import load_community
from src.models.member import MemberModel


def solve_reference(community):
    """Solve the no-contract reference model R."""
    model = gp.Model("Reference_R")
    model.setParam("OutputFlag", 0)
    members = {}
    imports = {}
    exports = {}

    # Build consumers and their individual meters
    for data in community.members:
        n = data.consumer_id
        T = range(data.n_hours)

        members[n] = MemberModel(model, data).build()
        
        imports[n] = model.addVars(T, lb=0, name=f"{n}_import")
        exports[n] = model.addVars(T, lb=0, name=f"{n}_export")

        # Individual electricity balance
        for t in T:
            model.addLConstr(imports[n][t] - exports[n][t] == members[n].net_load[t], name=f"{n}_balance_{t}")

    # Objective: maximize total surplus
    grid_surplus = gp.quicksum(
        (data.energy_price[t] - data.export_tariff)
        * exports[data.consumer_id][t]
        -
        (data.energy_price[t] + data.import_tariff)
        * imports[data.consumer_id][t]
        for data in community.members
        for t in range(data.n_hours))

    local_cost = gp.quicksum(member.local_cost for member in members.values())

    model.setObjective(grid_surplus - local_cost, GRB.MAXIMIZE)

    # Solve
    model.optimize()

    if model.Status != GRB.OPTIMAL:
        raise RuntimeError(f"Optimization failed: {model.Status}")

    return model, members, imports, exports

def solve_individual(community):
    """Solve model I: separate meters with individual DSO contracts."""
    model = gp.Model("Individual_I")
    model.setParam("OutputFlag", 0)

    contract = community.contract
    discount = contract.tariff_discount_ratio
    penalty = contract.penalty_DKK_per_kWh
    dt = 1.0  # 1h

    members = {}
    imports = {}
    exports = {}
    grid_costs = {}

    # Build consumers and their individual contracts
    
    for data in community.members:
        n = data.consumer_id
        T = range(data.n_hours)
        cap = contract.individual_capacity_limit_kW[n]

        import_tariff = (1 - discount) * data.import_tariff
        export_tariff = (1 - discount) * data.export_tariff

        # Below-cap imports must be cheaper than excess imports.
        if penalty <= import_tariff:
            raise ValueError("The penalty must exceed the discounted import tariff for this below-cap/excess formulation.")

        members[n] = MemberModel(model, data).build()
        imports[n] = model.addVars(T, lb=0, name=f"{n}_import")
        exports[n] = model.addVars(T, lb=0, name=f"{n}_export")
        below_cap = model.addVars(T, lb=0, name=f"{n}_below_cap")
        excess = model.addVars(T, lb=0, name=f"{n}_excess")

        for t in T:
            # Individual electricity balance
            model.addLConstr(imports[n][t] - exports[n][t] == members[n].net_load[t], name=f"{n}_balance_{t}")

            # Split imports into below-cap and excess amounts
            model.addLConstr(imports[n][t] == below_cap[t] + excess[t], name=f"{n}_import_split_{t}")

            # Only the below-cap amount is limited
            model.addLConstr(below_cap[t] <= cap[t], name=f"{n}_cap_{t}")

        # Daily grid bill, including the contract penalty
        grid_costs[n] = gp.quicksum(
            dt * (
                data.energy_price[t] * (imports[n][t] - exports[n][t])
                + import_tariff * below_cap[t]
                + export_tariff * exports[n][t]
                + penalty * excess[t]) for t in T)

    # Objective: maximize total surplus
    total_cost = gp.quicksum(members[n].local_cost + grid_costs[n] for n in members)

    model.setObjective(-total_cost, GRB.MAXIMIZE)

    model.optimize()

    if model.Status != GRB.OPTIMAL:
        raise RuntimeError(f"Individual model failed: status {model.Status}")

    # Return the actual grid bills for the results table.
    grid_cost_values = {n: cost.getValue() for n, cost in grid_costs.items()}

    return model, members, imports, exports, grid_cost_values

def solve_community(community):
    """Solve model C: all members behind one shared meter and contract."""

    model = gp.Model("Community_C")
    model.setParam("OutputFlag", 0)

    T = range(community.members[0].n_hours)
    dt = 1.0  # One-hour intervals

    contract = community.contract
    cap = contract.capacity_limit_kW

    import_tariff = ((1 - contract.tariff_discount_ratio) * community.import_tariff)
    export_tariff = ((1 - contract.tariff_discount_ratio) * community.export_tariff)
    penalty = contract.penalty_DKK_per_kWh

    if penalty <= import_tariff:
        raise ValueError("The penalty must exceed the discounted import tariff for this below-cap/excess formulation.")

    # Build the same consumers as in R and I
    members = {}

    for data in community.members:
        members[data.consumer_id] = MemberModel(model, data).build()

    # Create one shared grid meter
    imports = model.addVars(T, lb=0, name="community_import")
    exports = model.addVars(T, lb=0, name="community_export")
    below_cap = model.addVars(T, lb=0, name="community_below_cap")
    excess = model.addVars(T, lb=0, name="community_excess")

    balance = {}

    for t in T:
        balance[t] = model.addLConstr(
            dt * (gp.quicksum(member.net_load[t] for member in members.values())
                - imports[t] + exports[t]) == 0, name=f"community_balance_{t}")

        model.addLConstr(imports[t] == below_cap[t] + excess[t], name=f"community_import_split_{t}")
        model.addLConstr(below_cap[t] <= cap[t], name=f"community_cap_{t}")

    # Calculate the shared external grid bill
    grid_cost = gp.quicksum(
        dt * (
            community.energy_price[t] * (imports[t] - exports[t])
            + import_tariff * below_cap[t] + export_tariff * exports[t]
            + penalty * excess[t])
        for t in T)

    local_cost = gp.quicksum(member.local_cost for member in members.values())

    # Internal payments are transfers, not additional community costs.
    model.setObjective(-local_cost - grid_cost, GRB.MAXIMIZE)

    # Solve
    model.optimize()

    if model.Status != GRB.OPTIMAL:
        raise RuntimeError(f"Community model failed: status {model.Status}")

    # Extract internal settlement prices
    prices = {t: balance[t].Pi for t in T}

    return model, members, imports, exports, grid_cost.getValue(), prices