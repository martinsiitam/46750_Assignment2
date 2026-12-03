"""Settings that select one of the Question 1 models (R, I, C) in the shared community model.

Four switches describe how the community is connected and billed:

    metering    "individual": every member has its own meter at the grid.
                "shared":     the members sit behind one meter (the connection point) and trade energy internally.
    contract    "none":       no DSO contract, full tariffs.
                "individual": every member signs its own capacity contract.
                "community":  the community signs one contract at the connection point.
    tariffs_on  "member":     grid tariffs are charged on each member's own imports and exports.
                "shared":     grid tariffs are charged on the flows through the shared meter.
    cap         "none" | "individual" (each member gets a share of the cap) | "community" (one cap for everybody).

The contract terms can be changed for the sensitivity studies (beta = tariff discount, alpha = penalty per kWh above
the cap, cap_scale = factor on the cap). None means "use the value in the contract file". Build a variant with
dataclasses.replace(CONFIGS["C"], beta=0.5).
"""
from __future__ import annotations

from dataclasses import dataclass

DT = 1.0        # length of one time step in hours (so kW and kWh per hour are the same number)
IR_TOL = 1e-6   # DKK: a member whose cost is at most this much above its benchmark counts as "not worse off"
CAP_TOL_KW = 1e-4            # kW: an import counts as "above the cap" only when it exceeds the cap by more than this
CAP_BINDING_TOL_KW = 1e-6    # kW: the import below the cap counts as "at the cap" when it is this close to it
PRICE_DIFF_TOL = 1e-4        # DKK/kWh: a posted price counts as different from C's when the gap exceeds this
OPTIMAL_COST_TOL = 1e-8      # DKK: slack on a member's optimal cost when its other optimal schedules are searched
BUDGET_BALANCE_SLACK_DKK = 2.0   # DKK: Question 3 only, the expected budget may lie within ± this; Q2 keeps exact balance


@dataclass(frozen=True)
class DispatchConfig:
    name: str
    metering: str = "individual"
    contract: str = "none"
    tariffs_on: str = "member"
    cap: str = "none"
    beta: float | None = None       # tariff discount; always 0 without a contract
    alpha: float | None = None      # penalty in DKK per kWh imported above the cap
    cap_scale: float = 1.0          # multiplies the community cap and the individual caps

    def resolved_beta(self, contract) -> float:
        if self.contract == "none":
            return 0.0
        return contract.tariff_discount_ratio if self.beta is None else self.beta

    def resolved_alpha(self, contract) -> float:
        return contract.penalty_DKK_per_kWh if self.alpha is None else self.alpha

    @property
    def member_flows(self) -> bool:
        """True when every member needs its own import and export variables (own meter, or tariffs on own flows)."""
        return self.metering == "individual" or self.tariffs_on == "member"


CONFIGS: dict[str, DispatchConfig] = {
    # R: no contract. Every member has its own meter and pays the full tariffs (report section 1.1).
    "R": DispatchConfig("R", metering="individual", contract="none", tariffs_on="member", cap="none"),
    # I: every member signs its own contract, with its own share of the cap (section 1.2).
    "I": DispatchConfig("I", metering="individual", contract="individual", tariffs_on="member", cap="individual"),
    # C: one community contract and one cap at the connection point; the manager dispatches everybody (section 1.3).
    "C": DispatchConfig("C", metering="shared", contract="community", tariffs_on="shared", cap="community"),
    # Validation case required by the assignment: C without cap and discount, with tariffs on each member's own
    # flows, must give the same result as R.
    "C_R_limit": DispatchConfig("C^R-limit", metering="shared", contract="community", tariffs_on="member",
                                cap="none", beta=0.0),
}
