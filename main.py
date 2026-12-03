"""Assignment 2: one command per experiment.

    python main.py                                       print the base case (16 members, day d1)
    python main.py --question question1_base             model R (no contract)
    python main.py --question question1_individual       model I (individual contracts)
    python main.py --question question1_community        model C (community contract, central dispatch)
    python main.py --question question1_compare          R vs I vs C: settlement and individual rationality
    python main.py --question question1_sweep_discount   sensitivity to the tariff discount (also _cap, _penalty)
    python main.py --question validate_q1                C without cap and discount reproduces R
    python main.py --question question2_dp               model DP (posted prices, cap only)
    python main.py --question question2_dp_bb            DP^BB (+ budget balance)
    python main.py --question question2_dp_bb_ir         DP^BB,IR (+ individual rationality, one uniform price)
    python main.py --question question2_dp_bb_ir_fee     DP^BB,IR-fee (+ individual rationality, fixed fee per member)
    python main.py --question question2_compare          the pricing steps against R, I and C (about 15 min)
    python main.py --question question2_sweep_cap        the pricing steps along the cap factor (about 25 min)
    python main.py --question validate_q2                DP reproduces C; KKT residuals; indifferent member-hours
    python main.py --question question3_dp_det           DP^det: DP^BB at the expected preferences (theta = 1),
                                                         the deterministic baseline of Question 3
    python main.py --question question3_sdp --n_scenarios 5
                                                         SDP: one posted price for 5 equally likely preference
                                                         scenarios, expected welfare, budget balance in expectation;
                                                         --time_limit and --mip_focus set the solver
    python main.py --replay question3_dp_det --n_scenarios 5
                                                         replay DP^det's saved prices on the in-sample set of 5
                                                         scenarios: every member chooses alone (own choice), and
                                                         the coordinated benchmark (also --replay question3_sdp)
    python main.py --replay question3_dp_det --replay_set out_of_sample
                                                         the same on the 100 out-of-sample scenarios

    python main.py --question question1_base --days_comparison
                                                         one model on every day already solved, read from its CSV
                                                         files (nothing is solved); works with every model above
    python main.py --question question1_community --days_comparison --compare_with question2_dp_bb
                                                         two models on every day saved for both, one under the other;
                                                         --compare_with takes several models, e.g. R, I and C:
    python main.py --question question1_base --days_comparison --compare_with question1_individual question1_community
    python main.py --days_above_cap question1_base question1_individual question2_dp question2_dp_bb
                                                         hours and peak import above the cap of several models on
                                                         every saved day, as bars
    python main.py --member_savings question1_base question1_community question2_dp_bb --day d7
                                                         every member's saving against the first model under the
                                                         others, on one saved day
    python main.py --member_flows question2_dp_bb --day d1
                                                         every member's import, export, PV production and battery
                                                         charge and discharge in every hour of one saved day
    python main.py --weekly_rebates                      the rebates that bring every member back to its cheaper
                                                         alternative (R or I), settled daily and over the week, read
                                                         from question1_compare saved for d1 ... d7

Options: --visuals saves the figures (and shows them in an interactive terminal; --no-show never shows them),
--day d1..d7 picks another day, --members prints every member's data, --demo runs the scenario demo (Question 3).

Results are written to results/<question>/<model or experiment>/<day>/, for example results/Q1/C/d1/:
    Q1/R/, Q1/I/, Q1/C/            summary.csv, members.csv, hourly.csv, member_hourly.csv; with --visuals
                                   imports_vs_cap.png and members.png (and prices.png for C)
    Q1/compare/                    summary.csv, members.csv; with --visuals member_costs.png
    Q1/sweeps/                     <sweep>.csv, <sweep>_breakeven.csv; with --visuals <sweep>.png
    Q2/DP/, Q2/DP_BB/, ...         summary.csv, members.csv, hourly.csv, member_hourly.csv (with the indifferent
                                   member-hours); with --visuals imports_vs_cap.png and prices.png (C in grey)
    Q2/compare/                    summary.csv, members.csv; with --visuals member_benefits.png
    Q2/sweeps/                     cap.csv; with --visuals cap.png
    Q3/DP_det/                     as Q2/DP_BB/ (C in grey in the figures)
    Q3/SDP/<day>_N<n>/             summary.csv, hourly.csv (the posted prices), scenarios.csv and members.csv (the
                                   training scenarios)
    Q3/<model>/<day>_N<n>/         with --replay: replay_in_sample.csv (one row per scenario and tie-break),
                                   replay_in_sample_members.csv, replay_in_sample_summary.csv; the out-of-sample
                                   replay_out_of_sample*.csv go next to the policy's prices (Q3/DP_det/<day>/ or
                                   Q3/SDP/<day>_N<n>/)
    Q3/scenarios/<day>/            the scenarios used: in_sample_N<n>.csv, out_of_sample.csv
    <question>/<model>/days/       with --days_comparison: summary.csv (one row per day) and imports_vs_cap.png
    <question>/compare/days/       with --compare_with: <model>_vs_<model>.png, e.g. C_vs_DP_BB.png, R_vs_I_vs_C.png;
                                   with --days_above_cap: above_cap.png; with --weekly_rebates (Q1):
                                   rebates_days.csv, rebates_members.csv
    <question>/compare/<day>/      with --member_savings: member_savings_vs_<baseline>.png
    <question>/<model>/<day>/      with --member_flows: member_flows.png
The day folder is d1 ... d7; for a community other than the base one it is <community>_<day>.
"""
from __future__ import annotations

import argparse
import runpy
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from src.compare import load_weekly_rebates, missing_compare_days, print_compare, print_weekly_rebates, run_compare
from src.data_loader import DAYS, list_communities, load_community
from src.days import load_days, load_member_hourly, load_members, model_symbol, print_days
from src.experiments import SWEEPS, run_sweep
from src.models.deterministic_pricing import DETERMINISTIC
from src.models.dispatch import solve
from src.models.pricing import PRICING_CONFIGS, TIME_LIMIT_S, ModelNotSolved, save_no_solution, solve_pricing
from src.models.stochastic_pricing import StochasticConfig, StochasticPricing, print_stochastic, save_sdp_no_solution
from src.plotting import (plot_above_cap, plot_days, plot_days_models, plot_imports_vs_cap, plot_member_benefits,
                          plot_member_costs, plot_member_flows, plot_member_savings, plot_members, plot_prices,
                          plot_pricing_cap_sweep, plot_sweep, save_figures)
from src.q2_analysis import (print_pricing_cap_sweep, print_pricing_comparison, run_pricing_cap_sweep,
                             run_pricing_comparison)
from src.q3_replay import print_replay, replay, summary_table
from src.q3_scenarios import (COST_CHECK_TOL, IN_SAMPLE_SEED, N_IN_SAMPLE, N_OUT_OF_SAMPLE, OUT_OF_SAMPLE_SEED,
                              draw_scenarios, manifest, policy_problems, read_posted_prices)
from src.results import print_result, print_sweep
from src.validation import validate_q1, validate_q2

RESULTS_DIR = Path(__file__).resolve().parent / "results"


@dataclass
class Options:
    day_folder: str    # the last folder level: the day, with the community in front when it is not the base one
    visuals: bool      # also save the figures
    show: bool         # also open the figures in a window

    def folder(self, question: str, model: str) -> Path:
        """The output folder results/<question>/<model or experiment>/<day>."""
        return RESULTS_DIR / question / model / self.day_folder


def report_saved(paths: list[Path], folder: Path) -> None:
    print(f"\nSaved in {folder}: {', '.join(p.name for p in paths)}")


def run_q1_model(community, model: str, opt: Options) -> int:
    result = solve(community, model)
    print_result(result)
    folder = opt.folder("Q1", model)
    paths = result.save(folder)
    if opt.visuals:
        reference = solve(community, "R") if model != "R" else None   # R's import is drawn in grey for comparison
        figures = {folder / "imports_vs_cap.png": plot_imports_vs_cap(result, reference),
                   folder / "members.png": plot_members(result)}
        if "internal_price" in result.hourly:
            figures[folder / "prices.png"] = plot_prices(result)
        paths += save_figures(figures, opt.show)
    report_saved(paths, folder)
    return 0


def run_q1_compare(community, opt: Options) -> int:
    res = run_compare(community)
    print_compare(res)
    folder = opt.folder("Q1", "compare")
    paths = res.save(folder)
    if opt.visuals:
        paths += save_figures({folder / "member_costs.png": plot_member_costs(res)}, opt.show)
    report_saved(paths, folder)
    return 0


def run_q1_sweep(community, sweep: str, opt: Options) -> int:
    res = run_sweep(community, SWEEPS[sweep])
    print_sweep(res)
    folder = opt.folder("Q1", "sweeps")
    paths = res.save(folder)
    if opt.visuals:
        paths += save_figures({folder / f"{sweep}.png": plot_sweep(res)}, opt.show)
    report_saved(paths, folder)
    return 0


def run_q2_model(community, variant: str, opt: Options) -> int:
    folder = opt.folder("Q2", variant)
    try:
        result = solve_pricing(community, variant)
    except ModelNotSolved as err:   # whether a requirement can be met is itself a result, so it is saved too
        print(f"\nNo solution: {err}")
        report_saved(save_no_solution(folder, PRICING_CONFIGS[variant].name, err.status, TIME_LIMIT_S, err.closest),
                     folder)
        return 0
    print_result(result)
    paths = result.save(folder)
    if opt.visuals:
        central = solve(community, "C")   # DP tries to reproduce C, so C is drawn in grey for comparison
        figures = {
            folder / "imports_vs_cap.png": plot_imports_vs_cap(result, central),
            folder / "prices.png": plot_prices(result, central),
        }
        paths += save_figures(figures, opt.show)
    report_saved(paths, folder)
    return 0


def run_q2_compare(community, opt: Options) -> int:
    res = run_pricing_comparison(community)
    print_pricing_comparison(res)
    folder = opt.folder("Q2", "compare")
    paths = res.save(folder)
    if opt.visuals:
        paths += save_figures({folder / "member_benefits.png": plot_member_benefits(res)}, opt.show)
    report_saved(paths, folder)
    return 0


def run_q2_sweep(community, opt: Options) -> int:
    res = run_pricing_cap_sweep(community)
    print_pricing_cap_sweep(res)
    folder = opt.folder("Q2", "sweeps")
    paths = res.save(folder)
    if opt.visuals:
        paths += save_figures({folder / "cap.png": plot_pricing_cap_sweep(res)}, opt.show)
    report_saved(paths, folder)
    return 0


def run_q3_deterministic(community, opt: Options) -> int:
    """DP^det: DP^BB solved on the loaded community, which holds the expected preferences (theta = 1)."""
    folder = opt.folder("Q3", "DP_det")
    try:
        result = solve_pricing(community, DETERMINISTIC)
    except ModelNotSolved as err:   # saved too, so that older output files cannot be mistaken for this run
        print(f"\nNo solution: {err}")
        report_saved(save_no_solution(folder, DETERMINISTIC.name, err.status, TIME_LIMIT_S), folder)
        return 0
    print_result(result)
    paths = result.save(folder)
    if opt.visuals:
        central = solve(community, "C")   # drawn in grey for comparison, as in Question 2
        figures = {
            folder / "imports_vs_cap.png": plot_imports_vs_cap(result, central),
            folder / "prices.png": plot_prices(result, central),
        }
        paths += save_figures(figures, opt.show)
    report_saved(paths, folder)
    return 0


def run_q3_sdp(community, n: int, opt: Options, time_limit_s: float, mip_focus: int) -> int:
    """SDP trained on the in-sample set of n scenarios, started from DP^det's saved prices when they can be read.
    Returns 1 when the training checks fail; the files are then kept as diagnostics, and the replay refuses them."""
    # The inputs are checked before any old result is removed
    scenarios = draw_scenarios(community, n, IN_SAMPLE_SEED)
    try:
        start_prices = read_posted_prices(RESULTS_DIR / "Q3" / "DP_det" / opt.day_folder / "hourly.csv")
    except (OSError, ValueError) as err:
        print(f"\nDP^det's prices cannot be read ({err}); SDP is solved without a start")
        start_prices = None

    # Old prices and their replays go first, so that a replay never sits next to prices it did not use
    folder = RESULTS_DIR / "Q3" / "SDP" / f"{opt.day_folder}_N{n}"
    old = [folder / name for name in ("summary.csv", "hourly.csv", "scenarios.csv", "members.csv")]
    for path in old + list(folder.glob("replay_*")):
        path.unlink(missing_ok=True)
    manifest_folder = RESULTS_DIR / "Q3" / "scenarios" / opt.day_folder
    manifest_folder.mkdir(parents=True, exist_ok=True)
    manifest(community, scenarios, IN_SAMPLE_SEED).to_csv(manifest_folder / f"in_sample_N{n}.csv", index=False)
    report_saved([manifest_folder / f"in_sample_N{n}.csv"], manifest_folder)

    start = time.perf_counter()
    try:
        model = StochasticPricing(community, scenarios, StochasticConfig(), start_prices, time_limit_s, mip_focus)
        result = model.build().solve()
    except ModelNotSolved as err:   # saved too, so that the replay sees that this run has no prices
        print(f"\nNo solution: {err}")
        report_saved(save_sdp_no_solution(folder, err.status, n, time_limit_s, mip_focus,
                                          time.perf_counter() - start), folder)
        return 0
    print_stochastic(result)
    report_saved(result.save(folder), folder)
    if not result.summary["training_checks_ok"]:
        print(f"\nTraining checks failed: {result.summary['training_checks_failed']}. The files are kept for "
              f"diagnosis; these prices cannot be replayed.")
        return 1
    return 0


def policy_folder(question: str, day_folder: str, n: int) -> Path:
    """The folder that holds a Q3 policy's prices: DP^det's do not depend on the scenarios, SDP's on its training set
    of size n."""
    model = Q3_MODELS[question]
    return RESULTS_DIR / "Q3" / model / (day_folder if model == "DP_det" else f"{day_folder}_N{n}")


def run_q3_replay(question: str, community, n: int, replay_set: str, day_folder: str) -> int:
    """Replay a Q3 policy's saved prices on the in-sample set of size n or on the out-of-sample set. Only prices that
    passed their checks are replayed. The rows are always saved; the summary only when every cost check passes."""
    model = Q3_MODELS[question]
    price_folder = policy_folder(question, day_folder, n)
    problems = policy_problems(price_folder / "summary.csv", deterministic=(model == "DP_det"))
    if not problems:
        try:
            prices = read_posted_prices(price_folder / "hourly.csv")
        except (OSError, ValueError) as err:
            problems = [str(err)]
    if problems:
        command = f"python main.py --question {question}" + ("" if model == "DP_det" else f" --n_scenarios {n}")
        print(f"\nThe prices in {price_folder} cannot be replayed: {'; '.join(problems)}")
        print(f"Run {command} first (and check its summary).")
        return 1

    if replay_set == "in_sample":
        n_set, seed, set_file = n, IN_SAMPLE_SEED, f"in_sample_N{n}.csv"
        folder = RESULTS_DIR / "Q3" / model / f"{day_folder}_N{n}"
    else:
        n_set, seed, set_file = N_OUT_OF_SAMPLE, OUT_OF_SAMPLE_SEED, "out_of_sample.csv"
        folder = price_folder
    scenarios = draw_scenarios(community, n_set, seed)
    manifest_folder = RESULTS_DIR / "Q3" / "scenarios" / day_folder
    manifest_folder.mkdir(parents=True, exist_ok=True)
    manifest(community, scenarios, seed).to_csv(manifest_folder / set_file, index=False)
    report_saved([manifest_folder / set_file], manifest_folder)

    folder.mkdir(parents=True, exist_ok=True)
    summary_path = folder / f"replay_{replay_set}_summary.csv"
    summary_path.unlink(missing_ok=True)   # a summary of an older replay must never sit next to new rows
    print(f"\nReplaying {model}'s prices on {n_set} {replay_set.replace('_', '-')} scenarios (seed {seed})")
    start = time.perf_counter()
    scenario_rows, member_rows = replay(community, prices, scenarios, replay_set, seed)
    replay_time_s = time.perf_counter() - start
    paths = [folder / f"replay_{replay_set}.csv", folder / f"replay_{replay_set}_members.csv"]
    scenario_rows.to_csv(paths[0], index=False)
    member_rows.to_csv(paths[1], index=False)

    failed = member_rows[member_rows["cost_residual"] > COST_CHECK_TOL]
    if not failed.empty:
        print(f"\nCost check failed: these members' costs are more than {COST_CHECK_TOL:g} DKK from their optimal cost")
        print(failed[["scenario", "tie_break", "member", "cost", "optimal_cost", "cost_residual"]].to_string(index=False))
        print("No summary is written until the cause is found.")
        report_saved(paths, folder)
        return 1
    summary = summary_table(scenario_rows, member_rows, replay_time_s)
    print_replay(summary, member_rows)
    summary.to_csv(summary_path)
    report_saved(paths + [summary_path], folder)
    return 0

Q1_MODELS = {
    "question1_base": "R",
    "question1_individual": "I",
    "question1_community": "C",
}
Q1_SWEEPS = {
    "question1_sweep_discount": "discount",
    "question1_sweep_cap": "cap",
    "question1_sweep_penalty": "penalty",
}
Q2_MODELS = {
    "question2_dp": "DP",
    "question2_dp_bb": "DP_BB",
    "question2_dp_bb_ir": "DP_BB_IR",
    "question2_dp_bb_ir_fee": "DP_BB_IR_fee",
}
QUESTIONS = (list(Q1_MODELS) + ["question1_compare"] + list(Q1_SWEEPS) + ["validate_q1"]
             + list(Q2_MODELS) + ["question2_compare", "question2_sweep_cap", "validate_q2"])
Q3_MODELS = {"question3_dp_det": "DP_det", "question3_sdp": "SDP"}
QUESTIONS += list(Q3_MODELS)


def run_days_comparison(question: str, community: str, show: bool) -> int:
    """One model on every day that is already solved, read from its CSV files. The figure is always saved, because
    it is the point of this command."""
    q, model = question_and_model(question)
    res = load_days(RESULTS_DIR, q, model, community)
    if not res.days:
        print(f"\nNo saved day for {question} yet: run it with --day d1 ... d7 first.")
        return 1
    print_days(res)
    folder = RESULTS_DIR / q / model / ("days" if community == "base" else f"{community}_days")
    paths = res.save(folder)
    paths += save_figures({folder / "imports_vs_cap.png": plot_days(res)}, show)
    report_saved(paths, folder)
    return 0


def run_days_models(questions: list[str], community: str, show: bool) -> int:
    """Two or more models on every day saved for all of them, read from their CSV files, the first model's panel on
    top. The figure goes to results/<Q>/compare/days/<model>_vs_<model>....png, with Q2 if any model is a Q2 model."""
    models = [question_and_model(question) for question in questions]
    results = [load_days(RESULTS_DIR, q, model, community) for q, model in models]
    shared = [d.day for d in results[0].days if all(d.day in res.table.index for res in results[1:])]
    if not shared:
        print(f"\nNo day is saved for all of {', '.join(questions)} yet.")
        return 1
    for res in results:
        print_days(res)
    print(f"\nDays shown (saved for all): {', '.join(shared)}")
    q = "Q2" if any(q == "Q2" for q, _ in models) else "Q1"
    folder = RESULTS_DIR / q / "compare" / ("days" if community == "base" else f"{community}_days")
    name = "_vs_".join(model for _, model in models)
    paths = save_figures({folder / f"{name}.png": plot_days_models(results)}, show)
    report_saved(paths, folder)
    return 0


def run_days_above_cap(questions: list[str], community: str, show: bool) -> int:
    """Several models on every day saved for any of them, read from their CSV files: the hours and the peak import
    above the cap. The figure goes to results/<Q>/compare/days/above_cap.png, with Q2 if any model is a Q2 model."""
    models = [question_and_model(question) for question in questions]
    results = [load_days(RESULTS_DIR, q, model, community) for q, model in models]
    days = [day for day in DAYS if any(day in res.table.index for res in results)]
    if not days:
        print(f"\nNo day is saved for {', '.join(questions)} yet.")
        return 1
    for res in results:
        print_days(res)
    print(f"\nDays shown (saved for at least one model): {', '.join(days)}")
    q = "Q2" if any(q == "Q2" for q, _ in models) else "Q1"
    folder = RESULTS_DIR / q / "compare" / ("days" if community == "base" else f"{community}_days")
    paths = save_figures({folder / "above_cap.png": plot_above_cap(results, days)}, show)
    report_saved(paths, folder)
    return 0


def run_member_savings(questions: list[str], day_folder: str, show: bool) -> int:
    """Every member's saving against the first model (the baseline) under each of the other models, on one day, read
    from the saved members.csv files. The figure goes to results/<Q>/compare/<day>/member_savings_vs_<baseline>.png,
    with Q2 if any model is a Q2 model."""
    (q_base, base_model), *others = [question_and_model(question) for question in questions]
    base = load_members(RESULTS_DIR, q_base, base_model, day_folder)
    models = {model_symbol(q, model): load_members(RESULTS_DIR, q, model, day_folder) for q, model in others}
    if base is None or all(m is None for m in models.values()):
        print(f"\nNo solution is saved for {day_folder} for {questions[0]} or for any of the other models.")
        return 1
    q = "Q2" if any(q == "Q2" for q, _ in [(q_base, base_model)] + others) else "Q1"
    folder = RESULTS_DIR / q / "compare" / day_folder
    figure = plot_member_savings(model_symbol(q_base, base_model), base, models, day_folder.split("_")[-1])
    paths = save_figures({folder / f"member_savings_vs_{base_model}.png": figure}, show)
    report_saved(paths, folder)
    return 0


def run_member_flows(question: str, day_folder: str, show: bool) -> int:
    """Every member's flows in every hour under one model on one day, read from its saved CSV files. The figure goes
    to results/<Q>/<model>/<day>/member_flows.png, next to the model's other results of that day."""
    q, model = question_and_model(question)
    member_hourly = load_member_hourly(RESULTS_DIR, q, model, day_folder)
    if member_hourly is None:
        print(f"\nNo solution is saved for {question} on {day_folder}: run it with --day first.")
        return 1
    members = load_members(RESULTS_DIR, q, model, day_folder)
    folder = RESULTS_DIR / q / model / day_folder
    figure = plot_member_flows(model_symbol(q, model), members, member_hourly, day_folder.split("_")[-1])
    paths = save_figures({folder / "member_flows.png": figure}, show)
    report_saved(paths, folder)
    return 0


def run_weekly_rebates(community: str) -> int:
    """The rebates of C against the cheaper of R and I, settled daily and over the week, read from the comparisons
    saved for all seven days. The tables go to results/Q1/compare/days/."""
    missing = missing_compare_days(RESULTS_DIR, community)
    if missing:
        print(f"\nNo comparison saved for {', '.join(missing)}: run python main.py --question question1_compare "
              f"--day <day> for each of them first.")
        return 1
    res = load_weekly_rebates(RESULTS_DIR, community)
    print_weekly_rebates(res)
    folder = RESULTS_DIR / "Q1" / "compare" / ("days" if community == "base" else f"{community}_days")
    report_saved(res.save(folder), folder)
    return 0


def question_and_model(question: str) -> tuple[str, str]:
    """The question folder and the model folder of a model's command, e.g. question2_dp_bb -> ("Q2", "DP_BB")."""
    return ("Q1", Q1_MODELS[question]) if question in Q1_MODELS else ("Q2", Q2_MODELS[question])


def run_question(question: str, community, opt: Options) -> int:
    """Run one command. Returns the exit code: 0 on success, 1 if a validation check fails."""
    if question in Q1_MODELS:
        return run_q1_model(community, Q1_MODELS[question], opt)
    if question == "question1_compare":
        return run_q1_compare(community, opt)
    if question in Q1_SWEEPS:
        return run_q1_sweep(community, Q1_SWEEPS[question], opt)
    if question in Q2_MODELS:
        return run_q2_model(community, Q2_MODELS[question], opt)
    if question == "question2_compare":
        return run_q2_compare(community, opt)
    if question == "question2_sweep_cap":
        return run_q2_sweep(community, opt)
    if question == "validate_q1":
        passed = validate_q1(community)
    else:
        passed = validate_q2(community)
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--community", default="base", choices=list_communities())
    parser.add_argument("--day", default="d1", choices=[f"d{i}" for i in range(1, 8)])
    parser.add_argument("--members", action="store_true", help="print all member inputs")
    parser.add_argument("--question", choices=QUESTIONS, help="model or experiment to run")
    parser.add_argument("--demo", action="store_true", help="run the scenario-generation demonstration")
    parser.add_argument("--visuals", action="store_true", help="also save (and show) the figures")
    parser.add_argument("--no-show", action="store_true", help="with --visuals: save the figures without showing them")
    parser.add_argument("--days_comparison", action="store_true",
                        help="with the --question of one model: every saved day of it, read from the CSV files")
    parser.add_argument("--compare_with", nargs="+", choices=list(Q1_MODELS) + list(Q2_MODELS), metavar="QUESTION",
                        help="with --days_comparison: one or more other models, drawn under the first one")
    parser.add_argument("--days_above_cap", nargs="+", choices=list(Q1_MODELS) + list(Q2_MODELS), metavar="QUESTION",
                        help="the questions of several models: their hours and peak import above the cap on every "
                             "saved day, read from the CSV files")
    parser.add_argument("--member_savings", nargs="+", choices=list(Q1_MODELS) + list(Q2_MODELS), metavar="QUESTION",
                        help="a baseline model, then the models compared with it: every member's saving on --day, read "
                             "from the CSV files")
    parser.add_argument("--member_flows", choices=list(Q1_MODELS) + list(Q2_MODELS), metavar="QUESTION",
                        help="the question of one model: every member's flows in every hour of --day, read from the "
                             "CSV files")
    parser.add_argument("--weekly_rebates", action="store_true",
                        help="the rebates of C against the cheaper of R and I, settled daily and over the week, read "
                             "from the saved question1_compare results of every day")
    parser.add_argument("--replay", choices=list(Q3_MODELS), metavar="QUESTION",
                        help="the question of a Question 3 policy: replay its saved prices on a scenario set "
                             "(see --replay_set and --n_scenarios)")
    parser.add_argument("--replay_set", default="in_sample", choices=["in_sample", "out_of_sample"],
                        help=f"with --replay: the in-sample set of --n_scenarios scenarios (seed {IN_SAMPLE_SEED}), or "
                             f"the {N_OUT_OF_SAMPLE} out-of-sample scenarios (seed {OUT_OF_SAMPLE_SEED})")
    parser.add_argument("--n_scenarios", type=int, default=N_IN_SAMPLE,
                        help=f"Question 3: the size of the in-sample set (default {N_IN_SAMPLE}); 1 is the expected "
                             f"preference (theta = 1)")
    parser.add_argument("--time_limit", type=float, default=TIME_LIMIT_S,
                        help=f"question3_sdp: the solver's time limit in seconds (default {TIME_LIMIT_S})")
    parser.add_argument("--mip_focus", type=int, default=0, choices=[0, 1],
                        help="question3_sdp: Gurobi's MIPFocus, 0 (balanced, the default) or 1 (feasible solutions "
                             "first)")
    args = parser.parse_args()
    if args.n_scenarios < 1:
        parser.error("--n_scenarios must be at least 1")

    if args.weekly_rebates:
        return run_weekly_rebates(args.community)
    if args.days_above_cap:
        return run_days_above_cap(args.days_above_cap, args.community, not args.no_show and sys.stdin.isatty())
    if args.member_savings:
        if len(args.member_savings) < 2:
            parser.error("--member_savings needs a baseline model and at least one model to compare with it")
        day_folder = args.day if args.community == "base" else f"{args.community}_{args.day}"
        return run_member_savings(args.member_savings, day_folder, not args.no_show and sys.stdin.isatty())
    if args.member_flows:
        day_folder = args.day if args.community == "base" else f"{args.community}_{args.day}"
        return run_member_flows(args.member_flows, day_folder, not args.no_show and sys.stdin.isatty())

    if args.compare_with and not args.days_comparison:
        parser.error("--compare_with is used with --days_comparison")
    if args.days_comparison:
        if args.question not in Q1_MODELS and args.question not in Q2_MODELS:
            parser.error("--days_comparison needs the --question of one model, e.g. --question question1_base")
        show = not args.no_show and sys.stdin.isatty()
        if args.compare_with:
            return run_days_models([args.question] + args.compare_with, args.community, show)
        return run_days_comparison(args.question, args.community, show)

    community = load_community(args.community, day=args.day)
    print(community.summary())
    if args.members:
        for member in community.members:
            print("\n" + member.summary())
    if args.demo:
        runpy.run_module("src.scenario_generation", run_name="__main__")
    if args.replay:
        day_folder = community.day if community.community == "base" else f"{community.community}_{community.day}"
        return run_q3_replay(args.replay, community, args.n_scenarios, args.replay_set, day_folder)
    if args.question:
        # Figures open in a window only in an interactive terminal, so scripts never wait for a window to close.
        show = args.visuals and not args.no_show and sys.stdin.isatty()
        day_folder = community.day if community.community == "base" else f"{community.community}_{community.day}"
        options = Options(day_folder=day_folder, visuals=args.visuals, show=show)
        if args.question == "question3_sdp":
            return run_q3_sdp(community, args.n_scenarios, options, args.time_limit, args.mip_focus)
        if args.question in Q3_MODELS:
            return run_q3_deterministic(community, options)
        return run_question(args.question, community, options)
    return 0


if __name__ == "__main__":
    sys.exit(main())
