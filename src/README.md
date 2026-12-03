# What is in `src/`

Every experiment starts in `main.py` in the repository root. It reads the data, builds and solves a model with the
code in this folder, saves the results as CSV files and, with `--visuals`, draws the figures. The commands are listed
in the main [README](../README.md).

## The models

| Short name | Plain name | What it is |
|---|---|---|
| R | No contract | Every member minimises its own bill, with full grid tariffs and no cap |
| I | Individual contracts | Every member has its own share of the DSO contract (its own small cap) |
| C | Community contract, central dispatch | The manager schedules all members together under one community cap |
| DP | Dynamic pricing | The manager only sets hourly prices; every member then plans for itself |
| DP^BB | Dynamic pricing, balanced budget | As DP, and the members' payments exactly cover the community's grid bill |
| DP^BB,IR | Dynamic pricing, balanced budget, nobody worse off | As DP^BB, and with one price for all, no member pays more than with no contract |
| DP^BB,IR-fee | Dynamic pricing, balanced budget, member fees | As DP^BB, plus a fixed daily fee or rebate per member so that nobody is worse off |
| DP^det | Dynamic pricing, balanced budget, expected preferences | DP^BB solved at the members' expected preferences (θ = 1); Question 3 evaluates its prices on scenarios |
| SDP | Stochastic dynamic pricing | One set of hourly prices for N equally likely scenarios of the members' preferences: the members react in every scenario, the expected cost is minimised and the budget balances on average, within ±2 DKK (exactly with `--budget_slack 0`) |
| SDP^CC | Stochastic dynamic pricing, few budget violations | As SDP, and at most a share ε of the training scenarios may end with a budget deficit or with a surplus above the slack |
| SDP^CVaR | Stochastic dynamic pricing, risk-averse | As SDP, but the cost to minimise mixes the expected cost with the cost of the costliest scenarios (CVaR95), with weight λ |

The code and the CSV files use the short names; the figures use the plain names.

## The files

**`models/`: the optimisation models**

- `config.py`: the settings that turn the one community model into R, I or C: how the members are metered, whether
  there is a contract, which tariffs apply and how tight the cap is. Also the constants that all files share
  (the time step and the tolerances), and the budget slack of Question 3's SDP models (`BUDGET_BALANCE_SLACK_DKK`),
  which only Question 3 reads.
- `member.py`: one member's household: its flexible demand, solar panel and battery, and the discomfort cost of
  moving demand away from what the member wants. Every model builds its 16 members from this file, so the members
  are the same in all models.
- `dispatch.py`: Question 1. One linear program that minimises the cost of the members (and, under C, the
  community's grid bill). With the settings from `config.py` it becomes R, I or C. It turns the solution into three
  tables (a summary, one row per member, one row per hour) and saves them.
- `member_kkt.py`: Question 2. The optimality conditions (KKT conditions) of one member who reacts to posted prices.
  Writing them as constraints lets the manager's problem "know" how every member will react to the prices it sets.
  For DP^BB,IR the battery's conditions also get limits, which makes the problem easier to solve and leaves out no
  reaction the member could have.
- `pricing.py`: Question 2. The manager's problem: choose hourly prices so that the community is as well off as
  possible, given how the members react (the conditions from `member_kkt.py`). This makes the two-level problem
  into one mixed-integer program. Switches add a balanced budget and "nobody worse off", which gives the variants
  DP, DP^BB, DP^BB,IR and DP^BB,IR-fee. DP^BB,IR is solved in two steps: first the prices that leave the members as
  little worse off than with no contract as possible, then, if nobody is worse off, the best prices for the
  community. If somebody stays worse off, the closest prices found are saved instead.
- `deterministic_pricing.py`: Question 3. The deterministic baseline DP^det: the DP^BB model of `pricing.py`,
  solved at the members' expected preferences (every profile scaling parameter at its mean, 1). That is the community
  as loaded, so the file only names the variant. Its prices are the baseline the stochastic models are compared with.
- `stochastic_pricing.py`: Question 3. SDP and its variants SDP^CC and SDP^CVaR, one model with settings. The manager
  posts one set of hourly prices before knowing which scenario happens. Every scenario gets its own copy of the
  members, their optimality conditions (from `member_kkt.py`), the community meter and the exact grid bill. The
  manager minimises the expected community cost, and the members' payments cover the grid bill on average over the
  scenarios, within a small slack. SDP^CC limits the number of training scenarios with a deficit or a surplus above the slack; SDP^CVaR puts the
  cost of the costliest scenarios into the objective. After the solve it rebuilds every scenario from the schedules
  and checks the solution against the solver's values (`training_checks_ok` in the summary). At N = 1 it also checks
  the result against DP^det (`baseline_check`).

**Experiments and checks**

- `compare.py`: Question 1. Solves R, I and C and compares them: total costs, what each member pays, and which
  members are better or worse off under the community contract. Also computes, from the saved comparisons of all
  seven days, the rebates that bring every member back to its cheaper alternative, settled daily and over the week.
- `experiments.py`: Question 1. Changes one contract term (the tariff discount, the cap or the penalty) step by step
  and solves R, I and C again at every step.
- `q2_analysis.py`: Question 2. Solves the pricing variants one requirement at a time and compares them with R, I
  and C; and does the same for a range of caps.
- `q3_scenarios.py`: Question 3. Draws the scenario sets (fixed seeds), turns a scenario into the members of that
  scenario, saves the scenarios used, and computes the results of one scenario from the members' schedules: the
  costs, the manager's budget, the import above the cap, and every member's cost against no contract. It also
  decides whether a policy's saved prices may be replayed: their checks passed, their settings and training set are
  the ones asked for, and the saved prices are the ones the checks were made on.
- `q3_replay.py`: Question 3. Replays a policy's saved prices on a scenario set: in every scenario every member
  reacts to the prices, once on its own (it changes its demand as little as possible among its cheapest schedules)
  and once coordinated (the cheapest schedules best for the community). Summarises the results over the set:
  expected cost, quantiles, CVaR95, budget deficits and surpluses, cap exceedance and members worse off.
- `q3_compare.py`: Question 3. Reads every saved policy (nothing is solved) and puts them side by side: the training
  result and both replays of each, every SDP model against DP^det on the same unseen scenarios, and base SDP at every
  number of training scenarios N. It uses the replay's own summary rule, so the numbers match the replay summaries,
  and it leaves out (and names) any policy or replay the replay checks would refuse.
- `validation.py`: the checks the assignment asks for. For example, C without cap and discount must give the same
  result as R, and DP must give the same result as C.

**Output**

- `results.py`: prints the results as tables in the console.
- `days.py`: reads the saved CSV files of one model on every day of the week (nothing is solved again), for the
  figures over the week, the bars of hours above the cap and the member-by-member figures of one saved day.
- `plotting.py`: draws the figures. Each model has a fixed colour in every figure. R, I and C each get two
  figures of their own: the import at the DSO meter against the cap, and a member-by-member figure with every
  member's cost, import and load deviation (under individual contracts also each member's own cap). C and the
  pricing variants also get a price figure: the price the members pay in every hour, with a table of the day's
  costs on top (total cost, local cost, grid bill, member payments and what the manager keeps). The figures over
  the week show one or more models on every saved day side by side, with the day-ahead price and the PV
  availability underneath.
- `q3_plotting.py`: the Question 3 figures, drawn from the tables of `q3_compare.py`: base SDP against the number
  of training scenarios, the expected cost against the risk each variant hedges, and the cost on the unseen
  scenarios of every policy. The SDP models share one colour (teal) and differ by marker shape; DP^det keeps its
  colour. Own choice gets panels of its own, because its costs lie about 100 DKK above the coordinated ones.

**Given with the assignment (used unchanged)**

- `data_loader.py`: reads the files in `data/` and returns the community: its members (demand, solar, battery,
  prices) and the DSO contract.
- `scenario_generation.py`: draws random variations of the members' profiles for Question 3.
