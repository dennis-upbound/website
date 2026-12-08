"""A routing policy: pick the candidate with the lowest expected cost for one request.

The decision models and the fitted rule estimate; this module only decides. Its shapes follow
task-router's routing (Candidate, Decision, a ladder that never routes back down), so the two
routers record decisions the same way.

    expected cost = price
                  + latency_usd_per_s * latency_s
                  + (failure_usd + failure_gap_multiple * price gap) * (1 - p_pass)

price and latency_s are this request's expected dollars and seconds on that candidate, from
Modelplane prices and Prometheus at runtime. p_pass is the calibrated chance the candidate's answer
is good enough. The price gap is the priciest candidate's price minus the cheapest's.

Today's router ("send to the frontier model when P(frontier needed) >= threshold") is the policy
with only failure_gap_multiple = 1 / threshold: see Policy.from_threshold.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Candidate:
    model: str
    price_usd: float
    p_pass: float
    latency_s: float = 0.0
    tier: int = 0  # higher is stronger; escalation never goes below the floor


@dataclass(frozen=True)
class Policy:
    name: str
    latency_usd_per_s: float = 0.0
    failure_usd: float = 0.0
    failure_gap_multiple: float = 0.0

    @classmethod
    def from_threshold(cls, threshold: float, name: str = "threshold") -> "Policy":
        return cls(name, failure_gap_multiple=1.0 / threshold)


@dataclass(frozen=True)
class Decision:
    chosen: Candidate
    costs: tuple[tuple[str, float], ...]  # every candidate's expected cost, for the trace
    policy: str


def expected_cost(c: Candidate, policy: Policy, gap: float) -> float:
    failure = policy.failure_usd + policy.failure_gap_multiple * gap
    return c.price_usd + policy.latency_usd_per_s * c.latency_s + failure * (1.0 - c.p_pass)


def choose(candidates: list[Candidate], policy: Policy, floor: int = 0) -> Decision:
    """The lowest expected cost at or above the floor. Ties go to the stronger tier."""
    allowed = [c for c in candidates if c.tier >= floor]
    if not allowed:
        raise ValueError(f"no candidate at or above tier {floor}")
    prices = [c.price_usd for c in candidates]
    gap = max(prices) - min(prices)
    costs = [(c, expected_cost(c, policy, gap)) for c in allowed]
    # Compare on a 1e-9 dollar grid so the last float bits can't decide.
    chosen = min(costs, key=lambda cc: (round(cc[1] * 1e9), -cc[0].tier, cc[0].model))[0]
    return Decision(chosen, tuple((c.model, cost) for c, cost in costs), policy.name)


def load(path: Path, threshold: float | None = None) -> dict[str, Policy]:
    """Policies from YAML. `threshold: rule` takes the fitted rule's threshold, passed in."""
    out = {}
    for name, spec in (yaml.safe_load(path.read_text()) or {}).items():
        spec = dict(spec or {})
        if spec.pop("threshold", None) == "rule":
            if threshold is None:
                raise ValueError(f"policy {name} needs the rule's threshold")
            out[name] = Policy.from_threshold(threshold, name)
        else:
            out[name] = Policy(name, **spec)
    return out
