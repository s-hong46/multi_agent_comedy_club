"""Bounded context construction for paper-aligned agent calls."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, List

import config
from utils.text_utils import approx_token_count, truncate_to_token_budget


@dataclass(frozen=True)
class BoundedContext:
    role_anchors: str
    short_term_buffer: str
    retrieved_memory_block: str

    def as_prompt_block(self) -> str:
        return (
            "Role anchors:\n"
            f"{self.role_anchors or '(none)'}\n\n"
            "Recent bounded context:\n"
            f"{self.short_term_buffer or '(empty)'}\n\n"
            "Retrieved community memory from earlier rounds:\n"
            f"{self.retrieved_memory_block or '(none)'}"
        )


def format_event_buffer(events: Iterable[dict[str, Any]], limit: int) -> str:
    rows: List[str] = []
    for event in list(events)[-limit:]:
        role = event.get("role") or event.get("type") or "event"
        author = event.get("author") or event.get("agent") or event.get("critic") or "unknown"
        content = event.get("content") or event.get("review") or ""
        if isinstance(content, dict):
            content = content.get("monologue") or content.get("text") or str(content)
        rows.append(f"[{role}] {author}: {truncate_to_token_budget(str(content), 70)}")
    return "\n".join(rows) if rows else "(empty)"


class BoundedContextBuilder:
    """Pack role anchors, short-term traces, and retrieved memory under a fixed budget."""

    def __init__(self, memory_store: Any) -> None:
        self.memory_store = memory_store

    def build(
        self,
        *,
        role_anchors: str,
        short_term_events: Iterable[dict[str, Any]] = (),
        memory_query: str = "",
        current_round: int,
        include_memory: bool = True,
    ) -> BoundedContext:
        role_anchors = truncate_to_token_budget(role_anchors or "(none)", config.CONTEXT_ROLE_ANCHOR_TOKENS)
        short_term = format_event_buffer(short_term_events, config.SHORT_TERM_BUFFER_L)
        short_term = truncate_to_token_budget(short_term, config.CONTEXT_SHORT_TERM_TOKENS)

        used = approx_token_count(role_anchors) + approx_token_count(short_term)
        memory_budget = max(0, min(config.MEMORY_BLOCK_TOKEN_BUDGET, config.CONTEXT_TOTAL_TOKEN_BUDGET - used))
        memory_block = ""
        if include_memory and memory_query and memory_budget > 0:
            memory_block = self.memory_store.build_memory_block(
                memory_query,
                current_round=current_round,
                budget=memory_budget,
            )
        return BoundedContext(role_anchors, short_term, memory_block)

