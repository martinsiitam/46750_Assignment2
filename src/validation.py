"""Validation checks of the Question 1 models (run: python main.py --question validate_q1).

V1 regression of the base-case numbers reported in the report (docs/RESULTS.md)
V2 limit case: C without cap, without discount, tariffs on own flows reproduces R
V3 accounting identities (objective = local + grid bill; settlement closes)
V4 ordering: the community never costs more than the individual contracts
V5 the file's individual-cap shares (report eq. 6) are compatible with SOME R-optimal schedule (R's optimum is not
   unique, so the shares are tested on R's optimal face, not against the one schedule a solve returns)
V6 cap limits: a non-binding cap changes nothing; the soft cap uses the allowance before the penalty
V7 dual sanity: the internal price lies between the export and the penalised import price
V8 invalid contract terms are rejected, both as config overrides and through the loaded community.contract
V9 member-level regression of the results quoted in the report (base, d1): member costs and the IR sets
V10 congestion-rent identity of C's settlement: manager budget = sum_t cap_t * mu_t (mu_t = cap dual)
V11 an unprepared member mix (cap and shares not recomputed, Table 11a) is rejected by I and C; R still solves
"""
from __future__ import annotations

import copy
from dataclasses import replace

import gurobipy as gp
import numpy as np
from gurobipy import GRB

from src.models.config import CONFIGS
from src.models.dispatch import CommunityDispatch

SHARE_ROUNDING = 5e-7   # the contract file gives the shares with 6 decimals


def _r_face(community, z_star: float) -> CommunityDispatch:
    """Model R restricted to its optimal face: surplus >= z* - eps (objective left to the caller)."""
    d = CommunityDispatch(community, CONFIGS["R"]).build()
    eps = 1e-7 * abs(z_star) + 1e-6
    d.m.addLConstr(-d.local_cost - d.grid_bill >= z_star - eps, name="R_optimal_face")
    return d


def shares_compatible_with_R(community, z_star: float) -> bool:
    """Is there an R-optimal schedule whose net-import shares round to the contract file's shares?"""
    d = _r_face(community, z_star)
    m, T = d.m, d.T
    net = {n: gp.quicksum(mt.imp[t] - mt.exp[t] for t in T) for n, mt in d.member_meters.items()}
    total = gp.quicksum(net.values())
    m.addLConstr(total >= 1.0, name="positive_total")         # keeps the linearised ratio valid
    for n, share in community.contract.share.items():
        m.addLConstr(net[n] - (share - SHARE_ROUNDING) * total >= 0, name=f"share_lo_{n}")
        m.addLConstr(net[n] - (share + SHARE_ROUNDING) * total <= 0, name=f"share_hi_{n}")
    m.setObjective(0.0, GRB.MINIMIZE)
    m.optimize()
    return m.Status == GRB.OPTIMAL


def r_face_ranges(community, z_star: float) -> dict:
    """How much R's reported metrics can move across its optimal face (LP-computable bounds)."""
    d = _r_face(community, z_star)
    m, T = d.m, d.T
    cap = d.cap_profile
    imp_t = {t: gp.quicksum(mt.imp[t] for mt in d.member_meters.values()) for t in T}
    gross = gp.quicksum(imp_t.values())
    above = m.addVars(T, lb=0.0, name="above_cap")
    m.addConstrs((above[t] >= imp_t[t] - cap[t] for t in T))
    peak = m.addVar(lb=0.0, name="peak")
    m.addConstrs((peak >= imp_t[t] for t in T))
    out = {}
    for key, expr, sense in (("daily_import_min", gross, GRB.MINIMIZE), ("daily_import_max", gross, GRB.MAXIMIZE),
                             ("energy_above_cap_min", above.sum(), GRB.MINIMIZE), ("peak_import_min", peak, GRB.MINIMIZE)):
        m.setObjective(expr, sense)
        m.optimize()
        out[key] = m.ObjVal if m.Status == GRB.OPTIMAL else float("nan")
    return out

# Base case (community "base", day d1) as reported in the report, section 1 (docs/RESULTS.md)
EXPECTED_BASE_D1 = {
    # energy_above_cap: 66.30 = R's DSO-best optimal schedule (tie-break D13). The report snapshot's 66.70 was one
    # arbitrary optimum of a degenerate LP (the face spans >= 66.30), so that report value is STALE.
    "R": dict(total_cost=398.24, daily_import=173.39, peak_import=27.60, energy_above_cap=66.30, hours_above_cap=9),
    "I": dict(total_cost=480.13, daily_import=167.54, peak_import=11.08, energy_above_cap=4.29, hours_above_cap=3),
    "C": dict(total_cost=372.16, daily_import=180.08, peak_import=9.39, energy_above_cap=0.00, hours_above_cap=0,
              local_cost=193.16, grid_bill=179.00, payments=342.77, manager_budget=163.77),
}
TOL_REPORT = 0.01   # numbers are reported with two decimals
TOL = 1e-6
DT_H = 1.0          # hours per time step
IR_TOL = 1e-6       # individual rationality: settled cost <= benchmark cost (+ solver noise)

# Member results quoted in the report (§1.1.3, §1.2.3, §1.3.3) and C's settled cost of every member (base, d1)
EXPECTED_MEMBERS_BASE_D1 = {
    "R": {"C4": 27.10, "C4_PVB": 22.85, "C1_B": 25.53},
    "I": {"C1_B": 21.68, "C4": 50.35},
    "C": {"C1": 40.26, "C1_PV": 21.63, "C1_B": 34.86, "C1_PVB": 16.22, "C2": 43.27, "C2_PV": 24.63, "C2_B": 37.86,
          "C2_PVB": 19.23, "C3": 48.27, "C3_PV": 29.63, "C3_B": 42.86, "C3_PVB": 24.23, "C4": 50.27, "C4_PV": 31.63,
          "C4_B": 44.86, "C4_PVB": 26.23},
}
EXPECTED_IR_BASE_D1 = {
    "R": {"C1_PV", "C1_PVB", "C2_PVB"},
    "I": {"C1_PV", "C1_PVB", "C2_PV", "C2_PVB", "C3_PVB", "C4", "C4_PV", "C4_PVB"},
}


def ir_sets(R, I, C) -> tuple[set, set]:
    """Members not worse off under C's dual settlement than under R, and than under I."""
    settled = C.members["total_cost"]
    ir_r = {n for n in settled.index if settled[n] <= R.members.loc[n, "total_cost"] + IR_TOL}
    ir_i = {n for n in settled.index if settled[n] <= I.members.loc[n, "total_cost"] + IR_TOL}
    return ir_r, ir_i


class Checker:
    def __init__(self):
        self.failed: list[str] = []

    def check(self, cid: str, ok: bool, msg: str) -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] {cid}: {msg}")
        if not ok:
            self.failed.append(cid)


def _run(community, config):
    d = CommunityDispatch(community, config).build()
    return d, d.solve()


def validate_q1(community) -> bool:
    """Run V1-V11 on a community; return True when every check passes."""
    ck = Checker()
    contract = community.contract
    runs = {k: _run(community, CONFIGS[k]) for k in ("R", "I", "C", "C_R_limit")}
    res = {k: v[1] for k, v in runs.items()}
    R, I, C, L = res["R"], res["I"], res["C"], res["C_R_limit"]

    # V1 ------------------------------------------------------------------------------------------------
    if community.community == "base" and community.day == "d1":
        for name, expected in EXPECTED_BASE_D1.items():
            diffs = {k: res[name].summary[k] - v for k, v in expected.items()}
            worst = max(diffs, key=lambda k: abs(diffs[k]))
            ck.check(f"V1-{name}", all(abs(x) <= TOL_REPORT + 1e-9 for x in diffs.values()),
                     f"report numbers reproduced (largest diff {worst}: {diffs[worst]:+.4f})")
    else:
        print("[SKIP] V1: regression values exist only for the base community on d1")

    # V2 ------------------------------------------------------------------------------------------------
    d_obj = L.summary["total_cost"] - R.summary["total_cost"]
    ck.check("V2-cost", abs(d_obj) <= TOL, f"C^R-limit cost {L.summary['total_cost']:.4f} = R cost "
             f"{R.summary['total_cost']:.4f} (diff {d_obj:+.2e})")
    # Same optimal value is not enough: check that the limit case's member schedules are R-optimal, member by member.
    dL = runs["C_R_limit"][0]
    res_bal = max(abs(mt.imp[t].X - mt.exp[t].X - dL.members[n].net_load[t].getValue())
                  for n, mt in dL.member_meters.items() for t in dL.T)
    ck.check("V2-balance", res_bal <= TOL, f"member balances i - e = q hold (max residual {res_bal:.1e})")
    res_net = max(abs(sum(mt.imp[t].X - mt.exp[t].X for mt in dL.member_meters.values())
                      - (dL.shared.imp[t].X - dL.shared.exp[t].X)) for t in dL.T)
    ck.check("V2-netting", res_net <= TOL, f"sum of member net flows = shared net flow (max residual {res_net:.1e})")
    p_t = L.hourly["price"]
    mh = L.member_hourly.join(p_t, on="hour")
    r_grid = (DT_H * ((mh["price"] + community.import_tariff) * mh["import"]
                      - (mh["price"] - community.export_tariff) * mh["export"])).groupby(mh["member"]).sum()
    r_cost = L.members["local_cost"] + r_grid                 # R's objective evaluated on the limit-case schedules
    d_member = (r_cost - R.members["total_cost"]).abs().max()
    ck.check("V2-R-cost", abs(r_cost.sum() - R.summary["total_cost"]) <= TOL and d_member <= TOL,
             f"R's cost on the C^R-limit schedules = R optimum in total and per member (max member diff {d_member:.1e}): "
             f"same optimal value with R-optimal member schedules")
    d_imp = np.abs(L.hourly["member_gross_import"].to_numpy() - R.hourly["import"].to_numpy()).max()
    print(f"[INFO] V2-dispatch: max hourly diff in gross member import vs R = {d_imp:.3f} kWh "
          f"(alternative optima of a degenerate LP are allowed; the checks above are what must hold)")

    # V3 ------------------------------------------------------------------------------------------------
    for name, r in res.items():
        s = r.summary
        ok = abs(s["local_cost"] + s["grid_bill"] - s["total_cost"]) <= 1e-6
        msg = "local cost + grid bill = objective"
        if "manager_budget" in s:
            settled = r.members["total_cost"].sum()
            ok &= abs(settled - (s["total_cost"] + s["manager_budget"])) <= 1e-6
            msg += "; members' settled cost = community cost + manager budget"
        else:
            ok &= abs(r.members["total_cost"].sum() - s["total_cost"]) <= 1e-6
            msg += "; member costs sum to the objective"
        ck.check(f"V3-{r.name}", ok, msg)

    # V4 ------------------------------------------------------------------------------------------------
    ck.check("V4", C.summary["total_cost"] <= I.summary["total_cost"] + TOL,
             f"cost(C) {C.summary['total_cost']:.2f} <= cost(I) {I.summary['total_cost']:.2f} "
             f"(I's dispatch is feasible for C, which also nets flows behind the meter)")

    # V5 ------------------------------------------------------------------------------------------------
    # The cap and the shares are PRESCRIBED benchmarks (contract file); our R schedule is one solver-selected optimum.
    z_star = -R.summary["total_cost"]
    net_R = R.members["import"] - R.members["export"]
    diff = max(abs(net_R[n] / net_R.sum() - contract.share[n]) for n in net_R.index)
    ok = shares_compatible_with_R(community, z_star)
    ck.check("V5", ok, f"file shares are compatible with an R-optimal schedule (rounding +/-{SHARE_ROUNDING:g}); "
             f"the selected R schedule differs from them by max {diff:.2e}")
    face = r_face_ranges(community, z_star)
    print(f"[INFO] V5-face: over R's optimal face, daily import in [{face['daily_import_min']:.2f}, "
          f"{face['daily_import_max']:.2f}] kWh (selected {R.summary['daily_import']:.2f}); energy above cap >= "
          f"{face['energy_above_cap_min']:.2f} kWh (selected {R.summary['energy_above_cap']:.2f}); peak >= "
          f"{face['peak_import_min']:.2f} kW (selected {R.summary['peak_import']:.2f})")

    # V6 ------------------------------------------------------------------------------------------------
    _, Cn = _run(community, replace(CONFIGS["C"], name="C^no-cap", cap="none"))
    _, Cbig = _run(community, replace(CONFIGS["C"], name="C^cap-x100", cap_scale=100.0))
    ok = (abs(Cbig.summary["total_cost"] - Cn.summary["total_cost"]) <= TOL
          and np.abs(Cbig.hourly["cap_dual"]).max() <= TOL and Cbig.summary["energy_above_cap"] <= TOL)
    ck.check("V6-slack", ok, f"cap x100: cost {Cbig.summary['total_cost']:.4f} = no-cap cost "
             f"{Cn.summary['total_cost']:.4f}, max |cap dual| {np.abs(Cbig.hourly['cap_dual']).max():.1e}")
    bad = 0
    for name in ("I", "C"):
        d = runs[name][0]
        meters = [d.shared] if d.shared is not None and d.shared.cap is not None else list(d.member_meters.values())
        for mt in meters:
            for t in d.T:
                if mt.excess[t].X > 1e-6 and mt.below[t].X < mt.cap[t] - 1e-6:
                    bad += 1
    ck.check("V6-soft-cap", bad == 0, f"no hour pays the penalty while below-cap allowance is unused ({bad} violations)")

    # V7 ------------------------------------------------------------------------------------------------
    d = runs["C"][0]
    p = C.hourly["price"].to_numpy()
    lam = C.hourly["internal_price"].to_numpy()
    # Excess import pays alpha *instead of* the tariff (tariff_cost = tau u + alpha v), so the dearest marginal
    # import costs p + max(tau_imp~, alpha) = p + alpha (alpha > tau_imp~ is enforced in build()).
    lo, hi = p - d.tau_exp, p + max(d.tau_imp, d.alpha)
    ok = bool(np.all(lam >= lo - 1e-6) and np.all(lam <= hi + 1e-6))
    ck.check("V7", ok, f"lambda_t in [p - tau_exp~, p + max(tau_imp~, alpha)] for all hours "
             f"(lambda - p ranges {np.min(lam - p):+.3f} .. {np.max(lam - p):+.3f} DKK/kWh)")

    # V8 ------------------------------------------------------------------------------------------------
    bad_terms = [dict(beta=1.5), dict(beta=-0.1), dict(alpha=-1.0), dict(alpha=float("inf")),
                 dict(cap_scale=0.0), dict(cap_scale=float("nan"))]
    good_terms = [dict(beta=0.0), dict(beta=1.0), dict(alpha=0.0, cap="none"), dict(cap_scale=0.5)]
    accepted_bad, rejected_good = [], []
    for kw in bad_terms:
        try:
            replace(CONFIGS["C"], **kw)
            accepted_bad.append(kw)
        except ValueError:
            pass
    for kw in good_terms:
        try:
            replace(CONFIGS["C"], **kw)
        except ValueError:
            rejected_good.append(kw)
    ck.check("V8-overrides", not accepted_bad and not rejected_good,
             f"invalid contract terms rejected ({len(bad_terms) - len(accepted_bad)}/{len(bad_terms)}), "
             f"valid edge values accepted ({len(good_terms) - len(rejected_good)}/{len(good_terms)})"
             + (f"; accepted invalid: {accepted_bad}" if accepted_bad else "")
             + (f"; rejected valid: {rejected_good}" if rejected_good else ""))
    # Second route (Table 11c): terms changed on the loaded contract object, with no config override
    mutations = {"beta=1.5": lambda c: setattr(c, "tariff_discount_ratio", 1.5),
                 "alpha=nan": lambda c: setattr(c, "penalty_DKK_per_kWh", float("nan")),
                 "alpha=-1": lambda c: setattr(c, "penalty_DKK_per_kWh", -1.0),
                 "negative cap": lambda c: setattr(c, "capacity_limit_kW", -np.abs(c.capacity_limit_kW))}
    accepted = []
    for label, mutate in mutations.items():
        com = copy.deepcopy(community)
        mutate(com.contract)
        try:
            CommunityDispatch(com, CONFIGS["C"]).build()
            accepted.append(label)
        except ValueError:
            pass
    ck.check("V8-contract", not accepted, f"invalid terms on community.contract rejected in build() "
             f"({len(mutations) - len(accepted)}/{len(mutations)})" + (f"; accepted: {accepted}" if accepted else ""))

    # V9 ------------------------------------------------------------------------------------------------
    if community.community == "base" and community.day == "d1":
        costs = {"R": R.members["total_cost"], "I": I.members["total_cost"], "C": C.members["total_cost"]}
        diffs = {f"{m}:{n}": costs[m][n] - v for m, table in EXPECTED_MEMBERS_BASE_D1.items() for n, v in table.items()}
        diffs["I:C4 discomfort"] = I.members.loc["C4", "discomfort_cost"] - 21.26
        diffs["C:combined settled"] = C.members["total_cost"].sum() - 535.93
        worst = max(diffs, key=lambda k: abs(diffs[k]))
        ck.check("V9-members", all(abs(x) <= TOL_REPORT + 1e-9 for x in diffs.values()),
                 f"{len(diffs)} member results quoted in the report reproduced (largest diff {worst}: {diffs[worst]:+.4f})")
        ir_r, ir_i = ir_sets(R, I, C)
        ok = ir_r == EXPECTED_IR_BASE_D1["R"] and ir_i == EXPECTED_IR_BASE_D1["I"]
        ck.check("V9-IR", ok, f"IR vs R: {sorted(ir_r)}; IR vs I: {len(ir_i)} members; both: {sorted(ir_r & ir_i)}")
    else:
        print("[SKIP] V9: member regression values exist only for the base community on d1")

    # V10 -----------------------------------------------------------------------------------------------
    rent, budget = C.summary["congestion_rent"], C.summary["manager_budget"]
    ck.check("V10", abs(rent - budget) <= 1e-6 * max(1.0, abs(budget)),
             f"manager budget {budget:.4f} = congestion rent sum_t cap_t*mu_t {rent:.4f} DKK")
    # A tie-break stage must not change the settlement: prices and cap values come from the economic stage (D14)
    for tb in ("min_exceedance", "min_gross_exchange"):
        Ct = _run(community, replace(CONFIGS["C"], name=f"C^{tb}", tie_break=tb))[1]
        d_lam = float(np.abs(Ct.hourly["internal_price"] - C.hourly["internal_price"]).max())
        d_set = float((Ct.members["total_cost"] - C.members["total_cost"]).abs().max())
        d_bud = abs(Ct.summary["manager_budget"] - budget)
        ck.check(f"V10-{tb}", d_lam <= 1e-9 and d_set <= 1e-4 and d_bud <= 1e-4,
                 f"C with tie-break {tb}: same prices (max diff {d_lam:.1e}), settled costs ({d_set:.1e}) "
                 f"and budget ({d_bud:.1e}) as C")

    # V11 -----------------------------------------------------------------------------------------------
    # An unprepared member mix (Table 11a) must be rejected by the contract models, while R still solves.
    mix = copy.deepcopy(community)
    mix.members = mix.members[:4]
    rejected = []
    for name in ("I", "C"):
        try:
            CommunityDispatch(mix, CONFIGS[name]).build()
        except ValueError:
            rejected.append(name)
    try:
        r_ok = CommunityDispatch(mix, CONFIGS["R"]).build().solve().summary["total_cost"] > 0
    except Exception:
        r_ok = False
    ck.check("V11", rejected == ["I", "C"] and r_ok,
             f"unprepared 4-member mix: contract models rejected {rejected}; R still solves: {r_ok}")

    print(f"\n{'ALL CHECKS PASSED' if not ck.failed else 'FAILED: ' + ', '.join(ck.failed)}")
    return not ck.failed
