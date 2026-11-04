"""Configuration of the community dispatch model: one parametrized model for R, I, C (and validation cases).

Four switches describe an arrangement:

    metering   : "individual" (one meter per member)  | "shared" (one connection point, internal balance)
    contract   : "none" (full tariffs, no cap)        | "individual" (own contract)  | "community" (one contract)
    tariffs_on : "member" (members' gross flows)      | "shared" (the shared meter's flows)
    cap        : "none" | "individual" (kappa_n x cap per member) | "community" (cap at the connection point)

Contract terms can be overridden for sensitivity studies (``beta``, ``alpha``, ``cap_scale``); ``None`` keeps the
value of the contract file. Use ``dataclasses.replace(CONFIGS["C"], beta=0.5)`` to build a variant.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

METERING = ("individual", "shared")
CONTRACTS = ("none", "individual", "community")
TARIFFS_ON = ("member", "shared")
CAPS = ("none", "individual", "community")
TIE_BREAKS = (None, "min_exceedance", "min_gross_exchange")


def check_contract_terms(name: str, beta=None, alpha=None, caps=(), tau_imp=None, cap_active: bool = False) -> None:
    """Reject economically invalid contract terms (None = not given, not checked).

    A discount above 1 gives negative tariffs, which makes simultaneous import and export profitable and the LP
    unbounded; a negative penalty rewards exceedance; a negative or non-finite cap has no meaning. With a cap active
    the penalty must exceed the discounted import tariff, so the below-cap allowance is used before the excess.
    All comparisons are written so that NaN fails them.
    """
    if beta is not None and not (math.isfinite(beta) and 0.0 <= beta <= 1.0):
        raise ValueError(f"{name}: beta must be finite and in [0, 1], got {beta}")
    if alpha is not None and not (math.isfinite(alpha) and alpha >= 0.0):
        raise ValueError(f"{name}: alpha must be finite and >= 0, got {alpha}")
    for label, profile in caps:
        values = [float(v) for v in profile]
        if not all(math.isfinite(v) and v >= 0.0 for v in values):
            raise ValueError(f"{name}: {label} must be finite and >= 0 in every hour")
    if cap_active and not (alpha is not None and tau_imp is not None and alpha > tau_imp):
        raise ValueError(f"{name}: the penalty ({alpha}) must exceed the discounted import tariff ({tau_imp}) "
                         f"for the below-cap/excess split")


@dataclass(frozen=True)
class DispatchConfig:
    name: str
    metering: str = "individual"
    contract: str = "none"
    tariffs_on: str = "member"
    cap: str = "none"
    beta: float | None = None        # tariff discount beta^DSO; None = contract file (forced to 0 when contract="none")
    alpha: float | None = None       # penalty alpha^DSO (DKK/kWh); None = contract file
    cap_scale: float = 1.0           # multiplies the cap profile (and the individual caps): f'/1.3
    # Deterministic selection among alternative optima (lexicographic second stage on the welfare-optimal face):
    #   "min_exceedance"     least energy imported above the community cap (D13, used by R)
    #   "min_gross_exchange" least gross import + export; removes zero-cost cancelling flows (D14, sweeps of I and C)
    # Settlement duals are always read from the economic (first) stage.
    tie_break: str | None = None

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        """Reject inconsistent combinations of the switches."""
        for value, allowed, field in ((self.metering, METERING, "metering"), (self.contract, CONTRACTS, "contract"),
                                      (self.tariffs_on, TARIFFS_ON, "tariffs_on"), (self.cap, CAPS, "cap")):
            if value not in allowed:
                raise ValueError(f"{self.name}: {field}={value!r} not in {allowed}")
        if self.contract == "individual" and self.metering != "individual":
            raise ValueError(f"{self.name}: an individual contract needs individual metering")
        if self.contract == "community" and self.metering != "shared":
            raise ValueError(f"{self.name}: a community contract needs a shared meter")
        if self.cap == "individual" and self.contract != "individual":
            raise ValueError(f"{self.name}: individual caps come with individual contracts")
        if self.cap == "community" and self.contract != "community":
            raise ValueError(f"{self.name}: a community cap comes with a community contract")
        if self.tariffs_on == "shared" and self.metering != "shared":
            raise ValueError(f"{self.name}: tariffs on shared flows need a shared meter")
        if self.tie_break not in TIE_BREAKS:
            raise ValueError(f"{self.name}: tie_break={self.tie_break!r} not in {TIE_BREAKS}")
        # Explicit overrides are checked here; the values actually used (overrides OR the loaded contract) are
        # checked again in CommunityDispatch.build() with the same function (route through community.contract).
        check_contract_terms(self.name, beta=self.beta, alpha=self.alpha)
        if not (math.isfinite(self.cap_scale) and self.cap_scale > 0.0):
            raise ValueError(f"{self.name}: cap_scale must be finite and > 0, got {self.cap_scale}")

    # ------------------------------------------------------------------ resolved contract terms
    def resolved_beta(self, contract) -> float:
        if self.contract == "none":
            return 0.0
        return contract.tariff_discount_ratio if self.beta is None else self.beta

    def resolved_alpha(self, contract) -> float:
        return contract.penalty_DKK_per_kWh if self.alpha is None else self.alpha

    @property
    def member_flows(self) -> bool:
        """Members' own import/export variables are needed (own meter, or tariffs charged on member flows)."""
        return self.metering == "individual" or self.tariffs_on == "member"


CONFIGS: dict[str, DispatchConfig] = {
    # No contract: own meters, full tariffs on own flows (report section 1.1). R's optimum is not unique in its energy
    # above the cap (d1: 66.30-66.70+ kWh over the optimal face), so the DSO-best optimal schedule is selected (D13).
    "R": DispatchConfig("R", metering="individual", contract="none", tariffs_on="member", cap="none",
                        tie_break="min_exceedance"),
    # Individual contracts: own meter, discounted tariffs, own cap kappa_n x cap, own penalty (section 1.2).
    "I": DispatchConfig("I", metering="individual", contract="individual", tariffs_on="member", cap="individual"),
    # Community contract under central dispatch: one meter, one cap, internal dual settlement (section 1.3).
    "C": DispatchConfig("C", metering="shared", contract="community", tariffs_on="shared", cap="community"),
    # Validation limit case: C without cap, without discount, tariffs on each member's own flows == R.
    "C_R_limit": DispatchConfig("C^R-limit", metering="shared", contract="community", tariffs_on="member",
                                cap="none", beta=0.0),
}
