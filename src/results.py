"""Printing of DispatchResult objects (metrics are computed in src/models/dispatch.py)."""
from __future__ import annotations

from src.models.dispatch import DispatchResult


def print_result(result: DispatchResult) -> None:
    """Print the member table and the community summary of one solved configuration."""
    s, mem = result.summary, result.members
    shared = "internal_payment" in mem.columns
    pay_col, pay_label = ("internal_payment", "Payment") if shared else ("grid_cost", "Grid cost")

    print(f"\n========== MODEL {result.name}: MEMBER RESULTS ==========")
    header = (f"{'Member':<10} {'Load':>8} {'PV':>8} {'Import':>8} {'Export':>8} {'Net':>8} "
              f"{'Local cost':>11} {pay_label:>10} {'Total cost':>11}")
    print(header)
    print("-" * len(header))
    for n, r in mem.iterrows():
        print(f"{n:<10} {r['load']:>8.2f} {r['pv']:>8.2f} {r['import']:>8.2f} {r['export']:>8.2f} "
              f"{r['net_energy']:>8.2f} {r['local_cost']:>11.2f} {r[pay_col]:>10.2f} {r['total_cost']:>11.2f}")
    print("Energy: kWh | Costs: DKK" + (" | Payment > 0: paid to the manager" if shared else ""))
    if shared:
        print("Import/Export of a member behind a shared meter: positive/negative part of its net consumption.")

    print(f"\n========== MODEL {result.name}: COMMUNITY RESULTS ==========")
    if result.config.contract == "none":
        print(f"Contract terms:        none (full tariffs); feeder cap for reference = {s['cap_kW']:.2f} kW")
    else:
        print(f"Contract terms:        beta = {s['beta']:.2f}, alpha = {s['alpha']:.1f} DKK/kWh, "
              f"cap = {s['cap_kW']:.2f} kW (scale {s['cap_scale']:.2f}, {result.config.cap} cap)")
    print(f"Total economic cost:   {s['total_cost']:.2f} DKK")
    print(f"  local cost:          {s['local_cost']:.2f} DKK")
    print(f"  grid bill:           {s['grid_bill']:.2f} DKK")
    if shared:
        print(f"Net member payments:   {s['payments']:.2f} DKK")
        print(f"Manager budget:        {s['manager_budget']:.2f} DKK (payments - grid bill)")
    print(f"Daily grid imports:    {s['daily_import']:.2f} kWh")
    print(f"Daily grid exports:    {s['daily_export']:.2f} kWh")
    print(f"Peak grid import:      {s['peak_import']:.2f} kW")
    print(f"Hours above cap:       {s['hours_above_cap']}  "
          f"(aggregate import at/above the community cap in {s['hours_at_or_above_community_cap']} h)")
    if "hours_shared_cap_binding" in s:
        print(f"Shared cap binding:    {s['hours_shared_cap_binding']} h")
    if "member_hours_individual_cap_binding" in s:
        print(f"Individual caps:       binding in {s['member_hours_individual_cap_binding']} member-hours; "
              f"at least one member's cap binds in {s['hours_any_individual_cap_binding']} h")
    print(f"Energy above cap:      {s['energy_above_cap']:.2f} kWh (max {s['max_exceedance']:.2f} kW)")
    print(f"Solve: {s['solve_time_s']:.3f} s, {s['n_vars']} variables, {s['n_constrs']} constraints")


def print_sweep(res) -> None:
    """Compact console view of a contract sweep (src/experiments.py::SweepResult): R/I/C side by side per value."""
    import pandas as pd

    t = res.table
    wide = t.pivot(index="value", columns="model",
                   values=["total_cost", "energy_above_cap", "peak_import"]).sort_index()
    wide.columns = [f"{metric}_{m}" for metric, m in wide.columns]
    c = t[t["model"] == "C"].set_index("value").sort_index()
    for col in ("manager_budget", "n_IR_R", "n_IR_I"):
        if col in c:
            wide[f"{col}_C"] = c[col]
    keep = [f"total_cost_{m}" for m in ("R", "I", "C")] + [f"energy_above_cap_{m}" for m in ("R", "I", "C")] \
        + [f"peak_import_{m}" for m in ("R", "I", "C")] + [k for k in ("manager_budget_C", "n_IR_R_C", "n_IR_I_C") if k in wide]
    pd.set_option("display.width", 200)
    print(f"\n========== Q1 SWEEP '{res.spec.name}' over {res.spec.param} "
          f"(base {res.spec.base_value}; {res.community}, {res.day}) ==========")
    print("cost = total economic cost (DKK); above = energy above the cap (kWh); peak (kW); n_IR = members not worse off")
    print(wide[[k for k in keep if k in wide]].round(2).to_string())
    print("\nThresholds (bisected between the bracketing grid points; always/never = no change on the grid):")
    for _, b in res.breakevens.iterrows():
        if pd.isna(b["value"]):
            print(f"  {b['model']}: {b['event']}: {b['direction']} on the grid")
        else:
            print(f"  {b['model']}: {b['event']}: {b['direction']} at {res.spec.param} ~ {b['value']:.3f} "
                  f"(bracket [{b['lower']:.4f}, {b['upper']:.4f}]; holds at {b['holds_at']:.4f}, "
                  f"fails at {b['fails_at']:.4f})")
