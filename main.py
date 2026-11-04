"""Entry point of Assignment 2: one command per experiment.

    python main.py                                        # print the base case (16 members, day d1)
    python main.py --question question1_base              # model R (no contract)
    python main.py --question question1_individual        # model I (individual contracts)
    python main.py --question question1_community         # model C (community contract, central dispatch)
    python main.py --question validate_q1                 # validation checks V1-V8 of the Q1 models
    python main.py --question question1_community --visuals   # + figures (saved; shown in an interactive terminal)
    python main.py --question question1_community --visuals --no-show   # + figures, saved only
    python main.py --community my_mix --day d4 ...        # another community file / day
    python main.py --members                              # also print every member's input summary
    python main.py --demo                                 # scenario-generation demonstration (Question 3)

Results are written to results/<community>/ (CSV per model: members, hourly, member_hourly, summary).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.data_loader import list_communities, load_community
from src.models.dispatch import solve
from src.results import print_result

RESULTS_DIR = Path(__file__).resolve().parent / "results"

# question name -> configuration name in src/models/config.py
Q1_MODELS = {"question1_base": "R", "question1_individual": "I", "question1_community": "C"}
# question name -> sweep name in src/experiments.py (Q1 contract sensitivity study)
Q1_SWEEPS = {"question1_sweep_discount": "discount", "question1_sweep_cap": "cap", "question1_sweep_penalty": "penalty"}
QUESTIONS_IMPLEMENTED = [*Q1_MODELS, "question1_compare", *Q1_SWEEPS, "validate_q1"]  # add Q2/Q3 experiments here


def run_model(question: str, community, visuals: bool = False, show: bool = False) -> int:
    if question not in QUESTIONS_IMPLEMENTED:
        raise ValueError(f"{question} is not an implemented question")
    out_dir = RESULTS_DIR / community.community / community.day
    if question in Q1_MODELS:
        model = Q1_MODELS[question]
        result = solve(community, model)
        print_result(result)
        paths = result.save(out_dir, tag="q1")
        print(f"\nSaved: {', '.join(p.name for p in paths)} in {out_dir}")
        if visuals:
            from src.plotting import plot_model
            reference = solve(community, "R") if model != "R" else None   # grey no-contract reference in the plots
            figs = plot_model(result, reference, out_dir / "figures", show=show, tag="q1")
            print(f"Figures: {len(figs)} files in {out_dir / 'figures'}")
        return 0
    if question == "question1_compare":
        from src.compare import print_compare, run_compare
        res = run_compare(community)
        print_compare(res)
        paths = res.save(out_dir / "compare")
        print(f"\nSaved: {', '.join(p.name for p in paths)} in {out_dir / 'compare'}")
        if visuals:
            from src.plotting import plot_compare
            figs = plot_compare(res, out_dir / "compare" / "figures", show=show)
            print(f"Figures: {len(figs)} files in {out_dir / 'compare' / 'figures'}")
        return 0
    if question in Q1_SWEEPS:
        from src.experiments import SWEEPS, run_sweep
        from src.results import print_sweep
        res = run_sweep(community, SWEEPS[Q1_SWEEPS[question]])
        print_sweep(res)
        paths = res.save(out_dir / "sweeps")
        print(f"\nSaved: {', '.join(p.name for p in paths)} in {out_dir / 'sweeps'}")
        if visuals:
            from src.plotting import plot_sweep
            figs = plot_sweep(res, out_dir / "sweeps" / "figures", show=show)
            print(f"Figures: {len(figs)} files in {out_dir / 'sweeps' / 'figures'}")
        return 0
    if question == "validate_q1":
        from src.validation import validate_q1
        return 0 if validate_q1(community) else 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--community", default="base", choices=list_communities())
    parser.add_argument("--day", default="d1", choices=[f"d{i}" for i in range(1, 8)])
    parser.add_argument("--members", action="store_true", help="print all member inputs")
    parser.add_argument("--question", choices=QUESTIONS_IMPLEMENTED, help="model or experiment to run")
    parser.add_argument("--demo", action="store_true", help="run the scenario-generation demonstration")
    parser.add_argument("--visuals", action="store_true", help="also save (and show) the figures of the model")
    parser.add_argument("--no-show", action="store_true", help="with --visuals: save the figures without opening windows")
    args = parser.parse_args()

    community = load_community(args.community, day=args.day)
    print(community.summary())
    if args.members:
        for member in community.members:
            print("\n" + member.summary())
    if args.demo:
        import runpy
        runpy.run_module("src.scenario_generation", run_name="__main__")
    if args.question:
        # Windows open only in an interactive terminal: scripts and agents must never block on plt.show()
        show = args.visuals and not args.no_show and sys.stdin.isatty()
        return run_model(args.question, community, visuals=args.visuals, show=show)
    return 0


if __name__ == "__main__":
    sys.exit(main())
