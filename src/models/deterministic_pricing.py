"""Question 3: the deterministic baseline DP^det.

The manager does not know the members' reference profiles exactly: each profile is scaled by an uncertain parameter
theta (data/preference_uncertainty_params.json, src/scenario_generation.py) whose mean is 1. The deterministic
baseline posts the prices of DP^BB (Question 2, src/models/pricing.py) computed at this mean: theta = 1 for every
member, so every member keeps its reference profile of the day. That is exactly the community load_community returns,
so DP^det is DP^BB on the loaded community, under its own name.

DP^det does not use the scenarios. It is solved once per day, and its posted prices are evaluated on every in-sample
and out-of-sample set.
"""
from src.models.pricing import PricingConfig

DETERMINISTIC = PricingConfig("DP^det", budget_balance=True)
