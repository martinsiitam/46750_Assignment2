"""Entry point of the Assignment 2 starter package: load a community and summarize it.

    python main.py                                   # base case (16 members), day d1
    python main.py --community my_mix                # your own data/params_community_my_mix.json
    python main.py --day d4                          # another day of the week (and that day's cap)
    python main.py --members                         # also print every member's Assignment 1 summary
    python main.py --demo                            # also run the scenario-generation demonstration (Question 3)

No model is provided: build your Assignment 1 model class on the ``InputData`` of each member, then the community
models of the assignment (R, I, C, DP, ...) on top of it, one function per experiment, writing to ``results/``.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from src.data_loader import load_community, list_communities
from src.models.dispatch import solve_reference as question1_reference
from src.models.dispatch import solve_individual as question1_individual
from src.models.dispatch import solve_community as question1_community
from src.results import show_reference_results, member_results, show_community_results, show_community_contract_results

RESULTS_DIR = Path(__file__).resolve().parent / "results"

QUESTIONS_IMPLEMENTED = ["question1_base", "question1_individual", "question1_community"] # , "question2...." add when ready

def run_model(question, community):
    if question not in QUESTIONS_IMPLEMENTED:
        raise ValueError(f"{question} is not an implemented question")
    if question == "question1_base":
        model, members, imports, exports = question1_reference(community)
        show_reference_results(community, model, members, imports, exports)
    elif question == "question1_individual":
        model, members, imports, exports, grid_costs = question1_individual(community)
        individual_results = member_results(community, members, imports, exports, grid_costs=grid_costs)
        show_community_results(community, model, imports, individual_results)
    elif question == "question1_community":
        model, members, imports, exports, grid_cost, prices = question1_community(community)
        show_community_contract_results(community, model, members, imports, exports, grid_cost, prices)
    # TODO Q2 and Q3


def main() -> None:
    parser = argparse.ArgumentParser(description="Assignment 2 experiments", formatter_class=argparse.RawDescriptionHelpFormatter)
    # General settings
    parser.add_argument("--community",default="base",choices=list_communities())
    parser.add_argument("--day", default="d1", choices=[f"d{i}" for i in range(1, 8)])
    # Data inspection
    parser.add_argument("--members", action="store_true", help="Print all member inputs")
    # Question choice
    parser.add_argument("--question", choices=QUESTIONS_IMPLEMENTED, help="Select the model or experiment to run")
    # Demo
    parser.add_argument("--demo", action="store_true", help="Run scenario generation demo")
    
    # Parse arguments
    args = parser.parse_args()
    
    # Load community data
    community = load_community(args.community, day=args.day)
    
    # Print community summary
    print(community.summary())
    
    # Print members if asked for
    if args.members:
        for member in community.members:
            print("\n" + member.summary())
            
    # Run the correct question
    if args.question:
        run_model(args.question, community)
    
    """
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--community", default="base", help=f"base (shipped) or your own params_community_<name>.json; available: {list_communities()}")
    ap.add_argument("--day", default="d1", help="d1 (base case) ... d7")
    ap.add_argument("--members", action="store_true", help="print the Assignment 1 summary of every member")
    ap.add_argument("--demo", action="store_true", help="run the scenario-generation demonstration")
    args = ap.parse_args()

    com = load_community(args.community, day=args.day)
    print(com.summary(), "\n")
    if args.members:
        for m in com.members:
            print(m.summary(), "\n")
    print("Cap profile (kW):", " ".join(f"{x:.1f}" for x in com.contract.capacity_limit_kW))
    ic = com.contract.individual_capacity_limit_kW
    print("Individual caps in model I (kW), hour 0 / hour 11:",
          "  ".join(f"{cid} ({com.member(cid).archetype}) {ic[cid][0]:.2f}/{ic[cid][11]:.2f}" for cid in ("C1", "C1_PVB", "C4", "C4_PVB") if cid in com.member_ids))
    (RESULTS_DIR / args.community).mkdir(parents=True, exist_ok=True)
    if args.demo:
        import runpy
        runpy.run_module("src.scenario_generation", run_name="__main__")
    """

if __name__ == "__main__":
    main()
