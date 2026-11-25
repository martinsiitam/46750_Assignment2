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

    python main.py --question question1_base --days_comparison
                                                         one model on every day already solved, read from its CSV
                                                         files (nothing is solved); works with every model above
    python main.py --question question1_community --days_comparison --compare_with question2_dp_bb
                                                         two models on every day saved for both, one under the other
    python main.py --days_above_cap question1_base question1_individual question2_dp question2_dp_bb
                                                         hours and peak import above the cap of several models on
                                                         every saved day, as bars; the first model is the one the
                                                         others are compared with in the title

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
    <question>/<model>/days/       with --days_comparison: summary.csv (one row per day) and imports_vs_cap.png
    <question>/compare/days/       with --compare_with: <first model>_vs_<second model>.png, e.g. C_vs_DP_BB.png;
                                   with --days_above_cap: above_cap.png
The day folder is d1 ... d7; for a community other than the base one it is <community>_<day>.
"""
from __future__ import annotations

import argparse
import runpy
import sys
from dataclasses import dataclass
from pathlib import Path

from src.compare import print_compare, run_compare
from src.data_loader import DAYS, list_communities, load_community
from src.days import load_days, print_days
from src.experiments import SWEEPS, run_sweep
from src.models.dispatch import solve
from src.models.pricing import PRICING_CONFIGS, TIME_LIMIT_S, ModelNotSolved, save_no_solution, solve_pricing
from src.plotting import (plot_above_cap, plot_days, plot_days_pair, plot_imports_vs_cap, plot_member_benefits,
                          plot_member_costs, plot_members, plot_prices, plot_pricing_cap_sweep, plot_sweep,
                          save_figures)
from src.q2_analysis import (print_pricing_cap_sweep, print_pricing_comparison, run_pricing_cap_sweep,
                             run_pricing_comparison)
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


def run_days_pair(question: str, other_question: str, community: str, show: bool) -> int:
    """Two models on every day saved for both, read from their CSV files: the first model's panel on top. The figure
    goes to results/<Q>/compare/days/<first model>_vs_<second model>.png, with Q2 if either model is a Q2 model."""
    (q_first, first_model), (q_second, second_model) = question_and_model(question), question_and_model(other_question)
    first = load_days(RESULTS_DIR, q_first, first_model, community)
    second = load_days(RESULTS_DIR, q_second, second_model, community)
    shared = [d.day for d in first.days if d.day in {e.day for e in second.days}]
    if not shared:
        print(f"\nNo day is saved for both {question} and {other_question} yet.")
        return 1
    print_days(first)
    print_days(second)
    print(f"\nDays shown (saved for both): {', '.join(shared)}")
    q = "Q2" if "Q2" in (q_first, q_second) else "Q1"
    folder = RESULTS_DIR / q / "compare" / ("days" if community == "base" else f"{community}_days")
    paths = save_figures({folder / f"{first_model}_vs_{second_model}.png": plot_days_pair(first, second)}, show)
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
    parser.add_argument("--compare_with", choices=list(Q1_MODELS) + list(Q2_MODELS),
                        help="with --days_comparison: a second model, drawn under the first one")
    parser.add_argument("--days_above_cap", nargs="+", choices=list(Q1_MODELS) + list(Q2_MODELS), metavar="QUESTION",
                        help="the questions of several models: their hours and peak import above the cap on every "
                             "saved day, read from the CSV files")
    args = parser.parse_args()

    if args.days_above_cap:
        if len(args.days_above_cap) < 2:
            parser.error("--days_above_cap needs at least two models (the first is the one the others are compared "
                         "with)")
        return run_days_above_cap(args.days_above_cap, args.community, not args.no_show and sys.stdin.isatty())

    if args.compare_with and not args.days_comparison:
        parser.error("--compare_with is used with --days_comparison")
    if args.days_comparison:
        if args.question not in Q1_MODELS and args.question not in Q2_MODELS:
            parser.error("--days_comparison needs the --question of one model, e.g. --question question1_base")
        show = not args.no_show and sys.stdin.isatty()
        if args.compare_with:
            return run_days_pair(args.question, args.compare_with, args.community, show)
        return run_days_comparison(args.question, args.community, show)

    community = load_community(args.community, day=args.day)
    print(community.summary())
    if args.members:
        for member in community.members:
            print("\n" + member.summary())
    if args.demo:
        runpy.run_module("src.scenario_generation", run_name="__main__")
    if args.question:
        # Figures open in a window only in an interactive terminal, so scripts never wait for a window to close.
        show = args.visuals and not args.no_show and sys.stdin.isatty()
        day_folder = community.day if community.community == "base" else f"{community.community}_{community.day}"
        options = Options(day_folder=day_folder, visuals=args.visuals, show=show)
        return run_question(args.question, community, options)
    return 0


if __name__ == "__main__":
    sys.exit(main())
