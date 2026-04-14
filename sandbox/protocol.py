"""Paper-level protocol constants and validation helpers."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Sequence


class SandboxCondition(str, Enum):
    DISCUSSION = "discussion"
    BASELINE = "baseline"


EXPECTED_PERFORMERS = ["Emma", "Max", "Alice", "Leo", "Richard"]
EXPECTED_CRITICS = ["Luna", "Ethan", "Clara"]
EXPECTED_AUDIENCE = [
    "Sophia",
    "Iris",
    "Daniel",
    "Lily",
    "Jimmy",
    "Olivia",
    "Grace",
    "Jason",
    "Tom",
    "Mark",
    "Paul",
    "Julia",
    "Mia",
    "Victor",
    "Ryan",
    "Eli",
    "Eleanor",
    "Cassandra",
    "Elena",
    "Theo",
    "Leila",
    "Nathan",
    "Harold",
    "Margaret",
    "Ben",
    "Clint",
]
EXPECTED_HOST = "Jordan"

PERFORMANCES_PER_ROUND = len(EXPECTED_PERFORMERS)
CRITIC_REVIEWS_PER_ROUND = len(EXPECTED_PERFORMERS) * len(EXPECTED_CRITICS)
AUDIENCE_POSTS_PER_ROUND = len(EXPECTED_AUDIENCE)


@dataclass(frozen=True)
class ProtocolValidation:
    performers: list[str]
    critics: list[str]
    audience: list[str]
    host: str

    @property
    def all_names(self) -> list[str]:
        return self.performers + self.critics + self.audience + [self.host]


def normalize_condition(value: str | None) -> SandboxCondition:
    raw = (value or SandboxCondition.DISCUSSION.value).strip().lower()
    try:
        return SandboxCondition(raw)
    except ValueError as exc:
        raise ValueError("condition must be 'discussion' or 'baseline'") from exc


def _names(items: Iterable[object]) -> list[str]:
    return [str(getattr(item, "name", "")).strip() for item in items]


def _require_exact(label: str, actual: Sequence[str], expected: Sequence[str]) -> None:
    if list(actual) != list(expected):
        raise ValueError(
            f"Paper sandbox requires fixed {label}: expected {list(expected)}, got {list(actual)}"
        )


def validate_roster(
    performers: Sequence[object],
    critics: Sequence[object],
    audience: Sequence[object],
    host: object | None,
) -> ProtocolValidation:
    """Ensure the runtime agents match the paper's fixed N=35 roster."""

    performer_names = _names(performers)
    critic_names = _names(critics)
    audience_names = _names(audience)
    host_name = str(getattr(host, "name", "")).strip() if host is not None else ""

    _require_exact("performers in fixed order", performer_names, EXPECTED_PERFORMERS)
    _require_exact("critics", critic_names, EXPECTED_CRITICS)
    _require_exact("audience", audience_names, EXPECTED_AUDIENCE)
    if host_name != EXPECTED_HOST:
        raise ValueError(f"Paper sandbox requires host '{EXPECTED_HOST}', got '{host_name}'")

    all_names = performer_names + critic_names + audience_names + [host_name]
    if len(all_names) != 35 or len(set(all_names)) != 35:
        raise ValueError("Paper sandbox roster must contain exactly 35 unique agents")

    return ProtocolValidation(performer_names, critic_names, audience_names, host_name)


def discussion_order_index(agent_name: str) -> int:
    """Deterministic tie-breaker order for free-dialogue admission."""

    order = EXPECTED_PERFORMERS + EXPECTED_CRITICS + EXPECTED_AUDIENCE
    try:
        return order.index(agent_name)
    except ValueError:
        return len(order)

