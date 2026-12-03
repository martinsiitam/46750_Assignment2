"""Question 3: the saved policies side by side, and the N study. Solves nothing: it reads results/Q3/ and writes
results/Q3/compare/<day>/.

    policies_N<n>.csv   one row per policy, stage and tie-break at the sensitivity N: training (the solver-selected
                        schedules; for DP^det its own solution at theta = 1), in-sample and out-of-sample replays
    paired_N<n>.csv     every SDP-family policy minus DP^det on the same 100 unseen scenarios, under both tie-breaks:
                        the mean difference and its 95 % interval (1.96 standard errors)
    n_study.csv         base SDP (within the slack, and the exact-balance reference runs) at every saved N

Every number comes from summary_table (src/q3_replay.py), the rule of the replay summaries, applied to the saved
scenario rows. A policy enters only when its summary passes the replay gate (policy_problems: its checks passed, its
settings, training set and prices are the ones asked for); a replay only when its summary was written (every cost
check passed) and its rows hold the expected set, seed, size and price_id. Every folder with a summary gets a row, so
a run without a solution and anything refused stay visible, with the reason.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd

from src.models.stochastic_pricing import StochasticConfig
from src.q3_replay import COORDINATED, OWN_CHOICE, summary_table
from src.q3_scenarios import (BUDGET_TOL, IN_SAMPLE_SEED, N_OUT_OF_SAMPLE, OUT_OF_SAMPLE_SEED, policy_problems,
                              price_id, read_posted_prices)

TRAINING, IN_SAMPLE, OUT_OF_SAMPLE = "training", "in-sample", "out-of-sample"
# Runs whose solve times do not measure a machine of their own (from the Gurobi logs' start times)
NOTES = {("SDP", 3): "CPU shared with another solve for the first 7.5 min",
         ("SDP_slack2", 2): "CPU shared with another solve for the first 8 min"}
PAIRED_COLUMNS = ("total_cost", "manager_budget", "penalty_cost", "ir_shortfall_total")


@dataclass
class Policy:
    """One saved policy at one N: where its prices are, its summary, and what of it can be used."""
    key: str                            # "DP_det" or the SDP folder key, e.g. SDP_CC_eps1of3_slack2
    config: StochasticConfig | None     # None for DP^det
    n: int
    folder: Path                        # the folder of its prices
    summary: pd.Series | None
    problems: list[str] = field(default_factory=list)   # why the policy is left out (empty: it enters)
    missing: list[str] = field(default_factory=list)    # replays that are missing or refused
    stages: list[pd.DataFrame] = field(default_factory=list)   # summary_table rows, with a stage column
    out_rows: pd.DataFrame | None = None                # the validated out-of-sample scenario rows

    @property
    def model(self) -> str:
        return "DP^det" if self.config is None else self.config.name

    def value(self, name: str):
        """A field of the summary, None when it is missing or empty."""
        if self.summary is None or name not in self.summary or pd.isna(self.summary[name]):
            return None
        return self.summary[name]


def _fraction(summary: pd.Series, name: str) -> Fraction | None:
    value = summary.get(name)
    return None if value is None or pd.isna(value) else Fraction(str(value))


def config_from_summary(summary: pd.Series) -> StochasticConfig:
    """The settings a summary was made with; a summary from before the slack existed has slack 0."""
    slack = _fraction(summary, "budget_slack_dkk")
    return StochasticConfig(_fraction(summary, "epsilon"), _fraction(summary, "cvar_weight"),
                            Fraction(0) if slack is None else slack)


def target(policy: Policy) -> str:
    """What the policy was built to meet, in training."""
    config = policy.config
    if config is None:
        return "budget = 0 at theta = 1"
    text = "E[budget] = 0" if config.budget_slack == 0 else f"E[budget] within ±{config.budget_slack} DKK"
    if config.epsilon is not None:
        k = config.allowed_violations(policy.n)
        text += f"; at most {k} of {policy.n} outside [-{BUDGET_TOL:g}, {config.budget_slack}] DKK"
    if config.cvar_weight is not None:
        text += f"; lambda = {config.cvar_weight}"
    return text


def _dp_det_training(summary: pd.Series, members: pd.DataFrame) -> pd.DataFrame:
    """DP^det's own solution at theta = 1, in summary_table's columns (one scenario, so no distribution)."""
    budget = float(summary["manager_budget"])
    row = {"tie_break": "solver-selected", "set": "theta = 1", "seed": None, "n_scenarios": 1,
           "expected_total_cost": float(summary["total_cost"]),
           "expected_local_cost": float(summary["local_cost"]),
           "expected_energy_cost": float(summary["energy_cost"]),
           "expected_tariff_cost": float(summary["tariff_cost"]),
           "expected_penalty_cost": float(summary["penalty_cost"]),
           "expected_manager_budget": budget,
           "deficit_frequency": float(budget < -BUDGET_TOL),
           "expected_deficit": max(-budget, 0.0),
           "exceedance_frequency": float(float(summary["hours_above_cap"]) > 0),
           "expected_energy_above_cap": float(summary["energy_above_cap"]),
           "expected_members_worse_off": float(len(members) - int(summary["n_IR_R"])),
           "expected_ir_shortfall_total": float(summary["ir_shortfall_total"])}
    return pd.DataFrame([row]).set_index("tie_break")


def _replay(policy: Policy, replay_set: str, folder: Path, pid: str) -> pd.DataFrame | None:
    """A replay's validated scenario rows, or None (the reason goes to policy.missing)."""
    n_set, seed = (policy.n, IN_SAMPLE_SEED) if replay_set == "in_sample" else (N_OUT_OF_SAMPLE, OUT_OF_SAMPLE_SEED)
    label = replay_set.replace("_", "-")
    if not (folder / f"replay_{replay_set}_summary.csv").exists():
        policy.missing.append(f"no {label} replay with a summary in {folder}")
        return None
    rows = pd.read_csv(folder / f"replay_{replay_set}.csv")
    found = {name: set(rows[name]) for name in ("set", "seed", "n_scenarios", "price_id")}
    wanted = {"set": {replay_set}, "seed": {seed}, "n_scenarios": {n_set}, "price_id": {pid}}
    wrong = [f"{name} {sorted(found[name])} instead of {sorted(wanted[name])}" for name in wanted
             if found[name] != wanted[name]]
    for tie_break, group in rows.groupby("tie_break"):   # one row per scenario, probabilities summing to 1
        if group["scenario"].nunique() != n_set or len(group) != n_set or abs(group["probability"].sum() - 1) > 1e-9:
            wrong.append(f"{tie_break}: {len(group)} rows for {group['scenario'].nunique()} scenarios, probabilities "
                         f"summing to {group['probability'].sum():.6f}, not {n_set} scenarios summing to 1")
    if wrong:
        policy.missing.append(f"{label} replay refused: " + "; ".join(wrong))
        return None
    return rows


def load_policy(q3: Path, day_folder: str, n: int, config: StochasticConfig | None, folder: Path | None = None) -> Policy:
    """A policy's summary, gate verdict, training row and replays."""
    folder = folder or (q3 / "DP_det" / day_folder if config is None else q3 / config.key / f"{day_folder}_N{n}")
    key = "DP_det" if config is None else folder.parent.name   # the folder's name, also when it is not the key
    if not (folder / "summary.csv").exists():
        return Policy(key, config, n, folder, None, [f"no summary in {folder}"])
    summary = pd.read_csv(folder / "summary.csv", index_col=0)["value"]
    policy = Policy(key, config, n, folder, summary)
    if config is not None and config.key != folder.parent.name:
        policy.problems.append(f"the folder {folder.parent.name} does not hold the key of its settings, {config.key}")
    if config is not None and config.epsilon is not None and "band_upper_dkk" not in summary:
        policy.problems.append("made with the earlier deficit-only rule of SDP^CC; run it again")
    policy.problems += policy_problems(folder / "summary.csv", config is None,
                                       None if config is None else config.settings(), n)
    if policy.problems:
        return policy

    pid = price_id(read_posted_prices(folder / "hourly.csv"))
    if config is None:
        training = _dp_det_training(summary, pd.read_csv(folder / "members.csv"))
    else:
        training = summary_table(pd.read_csv(folder / "scenarios.csv"), pd.read_csv(folder / "members.csv"), np.nan)
    policy.stages.append(training.assign(stage=TRAINING))
    in_folder = q3 / "DP_det" / f"{day_folder}_N{n}" if config is None else folder
    for replay_set, replay_folder, stage in (("in_sample", in_folder, IN_SAMPLE),
                                             ("out_of_sample", folder, OUT_OF_SAMPLE)):
        rows = _replay(policy, replay_set, replay_folder, pid)
        if rows is None:
            continue
        members = pd.read_csv(replay_folder / f"replay_{replay_set}_members.csv")
        saved = pd.read_csv(replay_folder / f"replay_{replay_set}_summary.csv", index_col=0)
        policy.stages.append(summary_table(rows, members, float(saved["replay_time_s"].iloc[0])).assign(stage=stage))
        if replay_set == "out_of_sample":
            policy.out_rows = rows
    return policy


def find_policies(q3: Path, day_folder: str, n: int) -> list[Policy]:
    """DP^det and every results/Q3/SDP*/<day>_N<n>/ that holds a summary, ordered DP^det, SDP, SDP^CC, SDP^CVaR."""
    policies = [load_policy(q3, day_folder, n, None)]
    for summary_csv in sorted(q3.glob(f"SDP*/{day_folder}_N{n}/summary.csv")):
        config = config_from_summary(pd.read_csv(summary_csv, index_col=0)["value"])
        policies.append(load_policy(q3, day_folder, n, config, summary_csv.parent))
    order = {"DP^det": 0, "SDP": 1, "SDP^CC": 2, "SDP^CVaR": 3}

    def rank(policy: Policy):   # by model, exact balance first, then by epsilon or lambda
        c = policy.config
        if c is None:
            return (0, False, 0)
        setting = c.epsilon if c.epsilon is not None else c.cvar_weight if c.cvar_weight is not None else 0
        return (order[policy.model], c.budget_slack != 0, setting)
    return sorted(policies, key=rank)


def policy_table(policies: list[Policy]) -> pd.DataFrame:
    """One row per policy, stage and tie-break; a policy without usable results gets one row with its reasons."""
    frames = []
    for policy in policies:
        config = policy.config
        info = {
            "policy_key": policy.key, "model": policy.model, "n_scenarios": policy.n,
            "epsilon": None if config is None or config.epsilon is None else str(config.epsilon),
            "cvar_weight": None if config is None or config.cvar_weight is None else str(config.cvar_weight),
            "budget_slack_dkk": None if config is None else str(config.budget_slack),
            "target": target(policy), "status": policy.value("status"), "mip_gap": policy.value("mip_gap"),
            "cost_lower_bound": policy.value("cost_lower_bound"), "solve_time_s": policy.value("solve_time_s"),
            "first_solution_time_s": policy.value("first_solution_time_s"), "start": policy.value("start"),
            "n_vars": policy.value("n_vars"), "n_constrs": policy.value("n_constrs"), "n_sos": policy.value("n_sos"),
            "n_gen_constrs": policy.value("n_gen_constrs"), "note": NOTES.get((policy.key, policy.n)),
            "left_out": "; ".join(policy.problems + policy.missing) or None,
        }
        if not policy.stages:
            frames.append(pd.DataFrame([{**info, "stage": None}]))
            continue
        stages = pd.concat(policy.stages).reset_index()
        # Outside the band [-0.01, 2] DKK: a threshold shared by every policy, whatever its own training target
        stages["outside_band_frequency"] = stages["deficit_frequency"] + stages["surplus_frequency"]
        weight = None if config is None else config.cvar_weight
        if weight is not None:   # SDP^CVaR's own objective on every stage
            stages["risk_objective"] = ((1 - float(weight)) * stages["expected_total_cost"]
                                        + float(weight) * stages["total_cost_cvar95"])
        frames.append(stages.assign(**info))
    table = pd.concat(frames, ignore_index=True)
    first = list(info) + ["stage", "tie_break"]
    return table[first + [c for c in table.columns if c not in first]]


def paired_differences(policies: list[Policy]) -> pd.DataFrame:
    """Every SDP-family policy minus DP^det on the same unseen scenarios: mean and 95 % interval, both tie-breaks."""
    base = policies[0].out_rows   # find_policies puts DP^det first
    rows = []
    for policy in policies[1:]:
        if base is None or policy.out_rows is None:
            continue
        for tie_break in (COORDINATED, OWN_CHOICE):
            a = policy.out_rows[policy.out_rows["tie_break"] == tie_break].set_index("scenario").sort_index()
            b = base[base["tie_break"] == tie_break].set_index("scenario").sort_index()
            if not a.index.equals(b.index):
                raise ValueError(f"{policy.key}: the unseen scenarios differ from DP^det's")
            for column in PAIRED_COLUMNS:
                d = (a[column] - b[column]).to_numpy(dtype=float)
                half = 1.96 * d.std(ddof=1) / np.sqrt(len(d))
                rows.append({"policy_key": policy.key, "model": policy.model, "tie_break": tie_break,
                             "quantity": column, "mean_difference": d.mean(), "low_95": d.mean() - half,
                             "high_95": d.mean() + half, "share_below_dp_det": float((d < -1e-6).mean())})
    return pd.DataFrame(rows)


def _stage(policy: Policy, stage: str, tie_break: str | None = None) -> pd.Series | None:
    for frame in policy.stages:
        if frame["stage"].iloc[0] == stage:
            return frame.iloc[0] if tie_break is None else frame.loc[tie_break]
    return None


def n_study_table(q3: Path, day_folder: str) -> pd.DataFrame:
    """Base SDP within the slack and with exact balance at every saved N, with DP^det's in-sample replay of the same
    draws: training against out-of-sample, the solver's outcome and the time per added scenario."""
    sizes = sorted({int(m.group(1)) for path in q3.glob(f"SDP*/{day_folder}_N*")
                    if (m := re.fullmatch(rf"{re.escape(day_folder)}_N(\d+)", path.name))})
    rows = []
    for config in (StochasticConfig(), StochasticConfig(budget_slack=Fraction(0))):
        for n in sizes:
            if not (q3 / config.key / f"{day_folder}_N{n}" / "summary.csv").exists():
                continue
            policy, det = load_policy(q3, day_folder, n, config), load_policy(q3, day_folder, n, None)
            row = {"policy_key": config.key, "budget_slack_dkk": str(config.budget_slack), "n_scenarios": n,
                   "status": policy.value("status"), "mip_gap": policy.value("mip_gap"),
                   "cost_lower_bound": policy.value("cost_lower_bound"), "solve_time_s": policy.value("solve_time_s"),
                   "first_solution_time_s": policy.value("first_solution_time_s"),
                   "note": NOTES.get((config.key, n)), "left_out": "; ".join(policy.problems + policy.missing) or None}
            training, inside = _stage(policy, TRAINING), _stage(policy, IN_SAMPLE, COORDINATED)
            det_inside = _stage(det, IN_SAMPLE, COORDINATED)
            row.update({
                "training_cost": None if training is None else training["expected_total_cost"],
                "training_budget": None if training is None else training["expected_manager_budget"],
                "training_deficit_frequency": None if training is None else training["deficit_frequency"],
                "training_surplus_frequency": None if training is None else training["surplus_frequency"],
                "in_sample_coordinated_cost": None if inside is None else inside["expected_total_cost"],
                "dp_det_in_sample_coordinated_cost": None if det_inside is None else det_inside["expected_total_cost"],
                "dp_det_in_sample_deficit_frequency": None if det_inside is None else det_inside["deficit_frequency"],
                "dp_det_in_sample_surplus_frequency": None if det_inside is None else det_inside["surplus_frequency"],
            })
            for tie_break, short in ((COORDINATED, "coordinated"), (OWN_CHOICE, "own")):
                out = _stage(policy, OUT_OF_SAMPLE, tie_break)
                for column, name in (("expected_total_cost", "cost"), ("expected_manager_budget", "budget"),
                                     ("deficit_frequency", "deficit_frequency"),
                                     ("surplus_frequency", "surplus_frequency"),
                                     ("exceedance_frequency", "exceedance_frequency")):
                    row[f"out_{short}_{name}"] = None if out is None else out[column]
            rows.append(row)
    table = pd.DataFrame(rows)
    # Seconds per added scenario, only between neighbouring N that both solved to optimality
    table["seconds_per_added_scenario"] = None
    for key, group in table.groupby("policy_key"):
        group = group.sort_values("n_scenarios")
        for (i, a), (j, b) in zip(group.iterrows(), group.iloc[1:].iterrows()):
            if b["n_scenarios"] == a["n_scenarios"] + 1 and a["status"] == b["status"] == "optimal":
                table.loc[j, "seconds_per_added_scenario"] = float(b["solve_time_s"]) - float(a["solve_time_s"])
    det = load_policy(q3, day_folder, 1, None)
    det_out = {tie_break: _stage(det, OUT_OF_SAMPLE, tie_break) for tie_break in (COORDINATED, OWN_CHOICE)}
    # DP^det's out-of-sample result does not depend on N: one reference row
    reference = {"policy_key": "DP_det", "budget_slack_dkk": "0", "n_scenarios": None, "status": det.value("status"),
                 "left_out": "; ".join(det.problems + det.missing) or None}
    for tie_break, short in ((COORDINATED, "coordinated"), (OWN_CHOICE, "own")):
        out = det_out[tie_break]
        for column, name in (("expected_total_cost", "cost"), ("expected_manager_budget", "budget"),
                             ("deficit_frequency", "deficit_frequency"), ("surplus_frequency", "surplus_frequency"),
                             ("exceedance_frequency", "exceedance_frequency")):
            reference[f"out_{short}_{name}"] = None if out is None else out[column]
    return pd.concat([table, pd.DataFrame([reference])], ignore_index=True)


@dataclass
class Comparison:
    n: int
    policies: list[Policy]
    table: pd.DataFrame     # policies_N<n>.csv
    paired: pd.DataFrame    # paired_N<n>.csv
    n_study: pd.DataFrame   # n_study.csv

    def save(self, folder: Path) -> list[Path]:
        folder.mkdir(parents=True, exist_ok=True)
        paths = [folder / f"policies_N{self.n}.csv", folder / f"paired_N{self.n}.csv", folder / "n_study.csv"]
        self.table.to_csv(paths[0], index=False)
        self.paired.to_csv(paths[1], index=False)
        self.n_study.to_csv(paths[2], index=False)
        return paths


def compare_policies(q3: Path, day_folder: str, n: int) -> Comparison:
    policies = find_policies(q3, day_folder, n)
    return Comparison(n, policies, policy_table(policies), paired_differences(policies), n_study_table(q3, day_folder))


def print_comparison(result: Comparison) -> None:
    """Per policy: the training outcome, then the out-of-sample results under both tie-breaks; then what is left out."""
    print(f"\nQuestion 3 policies at N = {result.n} (out-of-sample: {N_OUT_OF_SAMPLE} unseen scenarios)")
    header = (f"{'policy':28s}{'status':>12s}{'gap':>9s}{'train cost':>11s} | {'tie-break':12s}{'cost':>8s}"
              f"{'CVaR95':>8s}{'budget':>9s}{'deficit':>8s}{'surplus':>8s}")
    print(header)
    for policy in result.policies:
        training = _stage(policy, TRAINING)
        gap = policy.value("mip_gap")
        start = (f"{policy.key:28s}{str(policy.value('status') or '-'):>12.12s}"
                 f"{'-' if gap is None else f'{float(gap):.2e}':>9s}"
                 f"{'-' if training is None else f'{training.expected_total_cost:.2f}':>11s} | ")
        lines = 0
        for tie_break in (COORDINATED, OWN_CHOICE):
            out = _stage(policy, OUT_OF_SAMPLE, tie_break)
            if out is None:
                continue
            print((start if lines == 0 else " " * len(start)) +
                  f"{tie_break:12s}{out.expected_total_cost:8.2f}{out.total_cost_cvar95:8.2f}"
                  f"{out.expected_manager_budget:9.2f}{out.deficit_frequency:8.2f}{out.surplus_frequency:8.2f}")
            lines += 1
        if lines == 0:
            print(start + "no out-of-sample result")
    left_out = [(p.key, reason) for p in result.policies for reason in p.problems + p.missing]
    if left_out:
        print("\nLeft out:")
        for key, reason in left_out:
            print(f"  {key}: {reason}")
    if not result.paired.empty:
        print("\nOut-of-sample total cost minus DP^det's, same scenarios (mean, 95 % interval, DKK)")
        cost = result.paired[result.paired["quantity"] == "total_cost"]
        for _, row in cost.iterrows():
            print(f"  {row.policy_key:28s}{row.tie_break:12s}{row.mean_difference:+8.2f} "
                  f"[{row.low_95:+.2f}, {row.high_95:+.2f}], cheaper in {row.share_below_dp_det:.0%}")
