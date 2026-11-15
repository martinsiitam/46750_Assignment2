"""Console tables of solved models and sweeps. The numbers themselves are computed in src/models and src/experiments."""
from __future__ import annotations

import pandas as pd

from src.experiments import SweepResult
from src.models.dispatch import DispatchResult


def print_result(result: DispatchResult) -> None:
    """Member table and community summary of one solved model (Q1 or Q2)."""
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

    print(f"\n========== MODEL {result.name}: COMMUNITY RESULTS ==========")
    if result.config.contract == "none":
        print(f"Contract terms:        none (full tariffs); feeder cap for reference = {s['cap_kW']:.2f} kW")
    else:
        print(f"Contract terms:        beta = {s['beta']:.2f}, alpha = {s['alpha']:.1f} DKK/kWh, "
              f"cap = {s['cap_kW']:.2f} kW (scale {s['cap_scale']:.2f}, {result.config.cap} cap)")
    print(f"Total economic cost:   {s['total_cost']:.2f} DKK (local cost {s['local_cost']:.2f}, "
          f"grid bill {s['grid_bill']:.2f})")
    if shared:
        budget = round(s["manager_budget"], 2) or 0.0   # no minus sign on a budget that rounds to zero
        print(f"Member payments:       {s['payments']:.2f} DKK; manager budget {budget:.2f} DKK "
              f"(payments - grid bill)")
    print(f"Daily grid import:     {s['daily_import']:.2f} kWh; export {s['daily_export']:.2f} kWh; "
          f"peak import {s['peak_import']:.2f} kW")
    print(f"Above the cap:         {s['hours_above_cap']} h, {s['energy_above_cap']:.2f} kWh "
          f"(max {s['max_exceedance']:.2f} kW); import at or above the cap in {s['hours_at_or_above_community_cap']} h")
    if "member_hours_individual_cap_binding" in s:
        print(f"Individual caps:       binding in {s['member_hours_individual_cap_binding']} member-hours; "
              f"at least one member's cap binds in {s['hours_any_individual_cap_binding']} h")
    print(f"Solve: {s['solve_time_s']:.3f} s, {s['n_vars']} variables, {s['n_constrs']} constraints")
    if "cost_gap_vs_C" in s:
        print_pricing(result)


def print_pricing(result: DispatchResult) -> None:
    """Question 2 results: comparison with C, individual rationality vs R, KKT residuals."""
    s, mem = result.summary, result.members
    print(f"\n========== MODEL {result.name}: PRICING ==========")
    print(f"Requirements:          budget balance = {s['budget_balance']}, "
          f"individual rationality = {s['individual_rationality']}")
    print(f"Cost vs C:             {s['cost_gap_vs_C']:+.4f} DKK (C: {s['total_cost_C']:.2f} DKK; "
          f"C's manager budget {s['manager_budget_C']:.2f} DKK)")
    print(f"Prices vs C's prices:  largest difference {s['max_price_diff_vs_C']:.4f} DKK/kWh, "
          f"in {s['hours_price_differs_from_C']} h")
    print(f"Budget vs real bill:   payments {s['payments']:.2f} - bill rebuilt from the net demand "
          f"{s['grid_bill_from_net_demand']:.2f} = {s['manager_budget_from_net_demand']:+.4f} DKK")
    print(f"Not worse off than R:  {s['n_IR_R']} of {len(mem)} members; total shortfall "
          f"{s['ir_shortfall_total']:.2f} DKK ({s['blocking_members'] or 'nobody'})")
    print(f"KKT residuals:         complementarity {s['max_complementarity_residual']:.1e}, "
          f"strong duality {s['max_strong_duality_residual']:.1e}")
    print(f"MILP:                  {s['n_sos']} either-or pairs (SOS1), MIP gap {s['mip_gap']:.1e}")
    print(f"Indifferent:           {s['indifferent_member_hours']} member-hours with several equally cheap schedules")
    has_fees = "fee" in mem
    if has_fees:
        print(f"Fees:                  the worse-off members get {s['fees_transferred']:.2f} DKK back, paid by the "
              f"members who gain; {s['n_IR_R_after_fee']} of {len(mem)} members not worse off than R after the fees")
    header = f"{'Member':<10} {'Cost':>9} {'Cost R':>9} {'Benefit':>9} {'Shortfall':>10}"
    header += f" {'Fee':>8} {'After fee':>10}" if has_fees else ""
    print("\n" + header)
    print("-" * len(header))
    for n, r in mem.iterrows():
        line = (f"{n:<10} {r['total_cost']:>9.2f} {r['cost_R']:>9.2f} {r['benefit_vs_R']:>9.2f} "
                f"{r['ir_shortfall']:>10.2f}")
        if has_fees:
            line += f" {r['fee']:>8.2f} {r['cost_after_fee']:>10.2f}"
        print(line)
    print("Benefit = cost under R - cost under this model, before any fee (DKK; >= 0 means not worse off)"
          + ("; fee > 0: the member pays extra, < 0: rebate" if has_fees else ""))


def print_sweep(res: SweepResult) -> None:
    """R, I and C side by side at every value of the swept contract term, then the break-evens."""
    t = res.table
    wide = t.pivot(index="value", columns="model", values=["total_cost", "energy_above_cap", "peak_import"])
    wide.columns = [f"{metric}_{m}" for metric, m in wide.columns]
    c = t[t["model"] == "C"].set_index("value")
    for col in ("manager_budget", "n_IR_R", "n_IR_I"):
        wide[f"{col}_C"] = c[col]
    pd.set_option("display.width", 200)
    print(f"\n========== Q1 SWEEP '{res.spec.name}' over {res.spec.param} "
          f"(base {res.spec.base_value}; {res.community}, {res.day}) ==========")
    print("cost = total economic cost (DKK); above = energy above the cap (kWh); peak (kW); "
          "n_IR = members not worse off")
    print(wide.sort_index().round(2).to_string())
    print("\nBreak-evens (between two grid points; 'always'/'never' = no change on the grid):")
    for _, b in res.breakevens.iterrows():
        if pd.isna(b["lower"]):
            print(f"  {b['model']}: {b['event']}: {b['direction']}")
        else:
            where = f"~ {b['value']:.2f}, " if pd.notna(b["value"]) else ""
            print(f"  {b['model']}: {b['event']}: {b['direction']} at {res.spec.param} {where}"
                  f"between {b['lower']:g} and {b['upper']:g}")
