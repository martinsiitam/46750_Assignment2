# CLAUDE.md

All project instructions are in AGENTS.md, which is shared with other AI tools. Follow it.

@AGENTS.md

## Claude Code specifics

- Use plan mode for any new model (DP, SDP variants) or sensitivity study. Base the plan on the
  workflow in AGENTS.md §5 and copy the agreed plan into `docs/PLAN.md`.
- At the end of every session that changed code, or after the user reported new results, update
  `docs/PLAN.md` and `docs/RESULTS.md` as described in AGENTS.md §5. This is part of the task.
- The shell is Windows. Never run the models yourself (AGENTS.md rule 16): give the user the commands. For Q2/Q3
  MILPs, give every solve a Gurobi `TimeLimit` and keep out-of-sample sets small, as the assignment advises.
