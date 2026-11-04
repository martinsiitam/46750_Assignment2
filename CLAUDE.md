# CLAUDE.md

All project instructions are in AGENTS.md, which is shared with other AI tools. Follow it.

@AGENTS.md

## Claude Code specifics

- Use plan mode for any new model (DP, SDP variants) or sensitivity study. Base the plan on the
  workflow in AGENTS.md §5 and copy the agreed plan into `docs/PLAN.md`.
- At the end of every session that changed code or results, update `docs/LOG.md`,
  `docs/PLAN.md` and `docs/RESULTS.md` as described in AGENTS.md §5. This is part of the task.
- The shell is Windows. Python runs are cheap for Q1; for Q2/Q3 MILPs, set a Gurobi `TimeLimit`
  while developing and keep out-of-sample sets small, as the assignment advises.
