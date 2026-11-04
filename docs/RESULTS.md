# RESULTS — registry of every number and figure in the report

Each row links a reported value to the command that produces it. When a re-run changes a value,
update the row and set *Report* to `STALE` until the human has updated Overleaf.
*Verified* = the date and commit at which the command was last run and the value matched.

## Commands

| ID | Command | Produces |
|---|---|---|
| E-Q1-R | `python main.py --question question1_base` | R: member table + community summary |
| E-Q1-I | `python main.py --question question1_individual` | I: member table + community summary |
| E-Q1-C | `python main.py --question question1_community` | C: member table, settlement, manager budget |

## Q1 base case (d1, base community)

| Quantity | Value | Source | Report | Verified |
|---|---|---|---|---|
| R total economic cost | 398.24 DKK | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-04 @963dc42 (+results.py fix) |
| R daily gross imports | 173.39 kWh | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-04 |
| R peak import | 27.60 kW | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-04 |
| R hours above cap / energy above cap | 9 h / 66.70 kWh | E-Q1-R | §1.1.3, Tab. 5 | 2026-11-04 |
| R cost C4 / C4_PVB | 27.10 / 22.85 DKK | E-Q1-R | §1.1.3 | 2026-11-04 |
| I total cost | 480.13 DKK | E-Q1-I | §1.2.3, Tab. 5 | 2026-11-04 |
| I daily imports / peak / above cap | 167.54 kWh / 11.08 kW / 4.29 kWh (3 h) | E-Q1-I | §1.2.3, Tab. 5 | 2026-11-04 |
| I cost C1_B / C4 (C4 discomfort) | 21.68 / 50.35 (21.26) DKK | E-Q1-I | §1.2.3 | 2026-11-04 |
| C total economic cost | 372.16 DKK | E-Q1-C | §1.3.3, Tab. 5 | 2026-11-04 |
| C local cost / grid bill | 193.16 / 179.00 DKK | E-Q1-C | §1.3.3 | 2026-11-04 |
| C net member payments / manager surplus | 342.77 / 163.77 DKK | E-Q1-C | §1.3.3 | 2026-11-04 |
| C imports / peak / above cap | 180.08 kWh / 9.39 kW / 0.00 kWh | E-Q1-C | §1.3.3, Tab. 5 | 2026-11-04 |
| C saving vs R / vs I | 26.08 DKK (6.55 %) / 107.97 DKK | derived | §1.4 | derived from the above |

## Figures

| Figure | Command | File | Report |
|---|---|---|---|
| _none yet_ | | | |

## Q3 scenario sets

| Set | N | Seed | Hyper-parameters | File |
|---|---|---|---|---|
| _none yet_ | | | | |
