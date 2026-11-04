# LOG — append-only session log

Newest entry at the **bottom**. One entry per working session (human or agent). Do not rewrite
old entries; correct them in a new one.

Template:

```
## YYYY-MM-DD — <agent or person> — <short title>
- Task / PLAN item:
- Changed: <files + one line each>
- Ran: <commands> → <key numbers, or "matches RESULTS.md">
- Validation: <checks run and outcome>
- Report impact: <sections that need updating in Overleaf, or "none">
- Open issues / next step:
```

---

## 2026-11-04 — Claude (Claude Code) — agent workflow setup
- Task / PLAN item: set up shared agent instructions for planning, executing and documenting the work.
- Changed: `AGENTS.md` (canonical rules), `CLAUDE.md` (imports AGENTS.md), `docs/{ASSIGNMENT,PLAN,DECISIONS,RESULTS,LOG,NOTATION}.md`;
  `src/results.py`: fixed `show_reference_results`, which shadowed the `member_results` function (UnboundLocalError).
- Ran: all three Q1 commands → every Q1 number in the report reproduced (see RESULTS.md).
- Validation: none of the formal checks yet (the R-limit case of C is still open).
- Report impact: none from the numbers. PLAN.md lists missing Q1 items (sensitivity study, by-type settlement analysis, figures) and nomenclature cleanup.
- Open issues / next step: `.gitignore` excludes `data/` (blocks the Q3 scenario deliverable); README needs one command per experiment.
