"""Result calculations and display for Assignment 2."""


def member_results(community, members, imports, exports, grid_costs=None):
    """Show individual consumer results for the reference model."""

    results = {}

    print("\n========== MEMBER RESULTS ==========")
    print(
        f"{'Member':<10} {'Load':>8} {'PV':>8} "
        f"{'Import':>8} {'Export':>8} "
        f"{'Local cost':>12} {'Grid cost':>12} {'Total cost':>12}"
    )
    print("-" * 92)

    for data in community.members:
        n = data.consumer_id
        T = range(data.n_hours)

        member = members[n]

        # Daily energy (1-hour intervals)
        load = sum(member.var["load"][t].X for t in T)
        pv = sum(member.var["pv"][t].X for t in T)
        imp = sum(imports[n][t].X for t in T)
        exp = sum(exports[n][t].X for t in T)

        # Local cost: discomfort + PV production
        local_cost = member.local_cost.getValue()

        # Grid cost: imports minus export revenue
        if grid_costs is None:
            # Reference model: full tariffs
            grid_cost = sum(
                (data.energy_price[t] + data.import_tariff)
                * imports[n][t].X
                - (data.energy_price[t] - data.export_tariff)
                * exports[n][t].X
                for t in T
            )
        else:
            # Individual contracts: use the bill from the solved model
            grid_cost = grid_costs[n]

        total_cost = local_cost + grid_cost

        results[n] = {
            "load": load,
            "pv": pv,
            "import": imp,
            "export": exp,
            "local_cost": local_cost,
            "grid_cost": grid_cost,
            "total_cost": total_cost,
        }

        print(
            f"{n:<10} {load:>8.2f} {pv:>8.2f} "
            f"{imp:>8.2f} {exp:>8.2f} "
            f"{local_cost:>12.2f} {grid_cost:>12.2f} {total_cost:>12.2f}"
        )

    print("\nEnergy: kWh | Costs: DKK")

    return results


def show_community_results(community, model, imports, member_results):
    """Show aggregate results for the reference model."""

    T = range(community.members[0].n_hours)
    cap = community.contract.capacity_limit_kW

    # Aggregate gross imports
    hourly_import = [sum(imports[n][t].X for n in imports) for t in T]

    # Exceedance of the DSO cap
    exceedance = [max(0.0, hourly_import[t] - cap[t]) for t in T]

    results = {
        "total_cost": -model.ObjVal,
        "total_surplus": model.ObjVal,
        "daily_import": sum(hourly_import),
        "daily_export": sum(r["export"] for r in member_results.values()),
        "peak_import": max(hourly_import),
        "hours_above_cap": sum(x > 1e-4 for x in exceedance),
        "energy_above_cap": sum(exceedance),
    }

    # Verify that individual costs sum to the model objective
    member_cost = sum(r["total_cost"] for r in member_results.values())

    if abs(member_cost - results["total_cost"]) > 1e-4:
        raise ValueError("Member costs do not match the model objective.")

    print("\n========== COMMUNITY RESULTS ==========")
    print(f"Total cost:          {results['total_cost']:.2f} DKK")
    print(f"Total surplus:       {results['total_surplus']:.2f} DKK")
    print(f"Daily gross imports: {results['daily_import']:.2f} kWh")
    print(f"Daily gross exports: {results['daily_export']:.2f} kWh")
    print(f"Peak gross import:   {results['peak_import']:.2f} kW")
    print(f"Hours above cap:     {results['hours_above_cap']}")
    print(f"Energy above cap:    {results['energy_above_cap']:.2f} kWh")

    return results


def show_community_contract_results(
    community, model, members, imports, exports, grid_cost, prices
):
    """Display member settlement and shared-meter results for model C."""

    T = range(community.members[0].n_hours)
    dt = 1.0
    member_results = {}

    print("\nQuestion 1 - Community Contract C")
    print("\n========== MEMBER RESULTS ==========")

    header = (
        f"{'Member':<10} {'Load':>8} {'PV':>8} {'Net energy':>12} "
        f"{'Local cost':>12} {'Payment':>12} {'Total cost':>12}"
    )
    print(header)
    print("-" * len(header))

    for data in community.members:
        n = data.consumer_id
        member = members[n]
        net_load = {t: member.net_load[t].getValue() for t in T}

        load = sum(dt * member.var["load"][t].X for t in T)
        pv = sum(dt * member.var["pv"][t].X for t in T)
        net_energy = sum(dt * net_load[t] for t in T)

        local_cost = member.local_cost.getValue()
        payment = sum(dt * prices[t] * net_load[t] for t in T)
        total_cost = local_cost + payment

        member_results[n] = {
            "load": load,
            "pv": pv,
            "net_energy": net_energy,
            "local_cost": local_cost,
            "internal_payment": payment,
            "total_cost": total_cost,
        }

        print(
            f"{n:<10} {load:>8.2f} {pv:>8.2f} {net_energy:>12.2f} "
            f"{local_cost:>12.2f} {payment:>12.2f} {total_cost:>12.2f}"
        )

    print("\nEnergy: kWh | Costs and payments: DKK")
    print("Positive payment: paid to manager. Negative payment: received.")

    # Community accounting
    local_total = sum(r["local_cost"] for r in member_results.values())

    total_payments = sum(r["internal_payment"] for r in member_results.values())

    total_cost = local_total + grid_cost
    manager_budget = total_payments - grid_cost

    # Check the reconstructed economic cost against the objective.
    if abs(total_cost + model.ObjVal) > 1e-4:
        raise ValueError("Community costs do not match the model objective.")

    exceedance = [max(0.0, imports[t].X - community.contract.capacity_limit_kW[t]) for t in T]

    community_results = {
        "total_cost": total_cost,
        "total_surplus": model.ObjVal,
        "local_cost": local_total,
        "grid_cost": grid_cost,
        "internal_payments": total_payments,
        "manager_budget": manager_budget,
        "daily_import": sum(dt * imports[t].X for t in T),
        "daily_export": sum(dt * exports[t].X for t in T),
        "peak_import": max(imports[t].X for t in T),
        "hours_above_cap": sum(x > 1e-4 for x in exceedance),
        "energy_above_cap": dt * sum(exceedance),
    }

    print("\n========== COMMUNITY RESULTS ==========")
    print(f"Total economic cost:   {total_cost:.2f} DKK")
    print(f"Total surplus:         {model.ObjVal:.2f} DKK")
    print(f"Total local cost:      {local_total:.2f} DKK")
    print(f"External grid bill:    {grid_cost:.2f} DKK")
    print(f"Net member payments:   {total_payments:.2f} DKK")
    print(f"Manager budget:        {manager_budget:.2f} DKK")
    print(f"Daily grid imports:    {community_results['daily_import']:.2f} kWh")
    print(f"Daily grid exports:    {community_results['daily_export']:.2f} kWh")
    print(f"Peak grid import:      {community_results['peak_import']:.2f} kW")
    print(f"Hours above cap:       {community_results['hours_above_cap']}")
    print(f"Energy above cap:      {community_results['energy_above_cap']:.2f} kWh")

    return member_results, community_results


def show_reference_results(community, model, members, imports, exports):
    """Display member results followed by community results."""
    results_by_member = member_results(community, members, imports, exports)
    community_results = show_community_results(community, model, imports, results_by_member)
    return results_by_member, community_results