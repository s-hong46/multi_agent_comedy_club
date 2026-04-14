"""Run the paired baseline/discussion experiment described in the paper.

Usage:
  cd backend
  python scripts/run_paper_experiment.py --rounds 50 --output-dir data/exports/run1
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import config
from models.simulation import SimulationEngine
from sandbox.protocol import (
    AUDIENCE_POSTS_PER_ROUND,
    CRITIC_REVIEWS_PER_ROUND,
    EXPECTED_AUDIENCE,
    EXPECTED_CRITICS,
    EXPECTED_HOST,
    EXPECTED_PERFORMERS,
    PERFORMANCES_PER_ROUND,
)
from utils.data_manager import data_manager


def snapshot_run(condition: str) -> dict:
    rounds = data_manager.load_rounds()
    events = data_manager.load_events()
    performances = []
    for event in events:
        if event.get("type") == "performance":
            performances.append(
                {
                    "round": event.get("round"),
                    "performer": event.get("performer"),
                    "topic": event.get("topic"),
                    "title": event.get("title"),
                    "monologue": event.get("content"),
                    "summary": event.get("summary"),
                }
            )
    return {
        "condition": condition,
        "rounds": rounds,
        "events": events,
        "performances": performances,
        "memory_items": rounds[-1].get("memory_items_total", 0) if rounds else 0,
    }


def run_condition(condition: str, rounds: int) -> dict:
    engine = SimulationEngine()
    engine.run_sync(condition=condition, total_rounds=rounds, session_name=f"paper-{condition}")
    result = snapshot_run(condition)
    data_manager.reset_data()
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=config.TOTAL_ROUNDS)
    parser.add_argument("--output-dir", type=str, default=str(config.EXPORT_DIR / "paper_run"))
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    discussion = run_condition("discussion", args.rounds)
    baseline = run_condition("baseline", args.rounds)

    with open(out_dir / "discussion.json", "w", encoding="utf-8") as f:
        json.dump(discussion, f, ensure_ascii=False, indent=2)
    with open(out_dir / "baseline.json", "w", encoding="utf-8") as f:
        json.dump(baseline, f, ensure_ascii=False, indent=2)

    paired = []
    base_lookup = {(row["round"], row["performer"]): row for row in baseline["performances"]}
    for row in discussion["performances"]:
        key = (row["round"], row["performer"])
        paired.append(
            {
                "round": row["round"],
                "performer": row["performer"],
                "topic": row["topic"],
                "discussion": row,
                "baseline": base_lookup.get(key),
            }
        )
    with open(out_dir / "paired_outputs.json", "w", encoding="utf-8") as f:
        json.dump(paired, f, ensure_ascii=False, indent=2)

    manifest = {
        "paper_sandbox": "Multi-Agent Comedy Club",
        "rounds": args.rounds,
        "conditions": ["discussion", "baseline"],
        "model_deployment": config.AZURE_OPENAI_DEPLOYMENT,
        "embedding_deployment": config.AZURE_OPENAI_EMBEDDING_DEPLOYMENT,
        "fixed_persona_path": str(config.FIXED_PERSONA_PATH),
        "fixed_topic_list_path": str(config.FIXED_TOPIC_LIST_PATH),
        "roster": {
            "performers": EXPECTED_PERFORMERS,
            "critics": EXPECTED_CRITICS,
            "audience": EXPECTED_AUDIENCE,
            "host": EXPECTED_HOST,
        },
        "per_round_expected_counts": {
            "topic_releases": 1,
            "performances": PERFORMANCES_PER_ROUND,
            "critic_reviews_discussion_only": CRITIC_REVIEWS_PER_ROUND,
            "audience_posts_discussion_only": AUDIENCE_POSTS_PER_ROUND,
            "max_free_dialogue_discussion_only": config.MAX_FREE_DIALOGUE_EVENTS,
            "max_silent_steps_discussion_only": config.MAX_SILENT_STEPS,
        },
        "bounded_context": {
            "total_token_budget": config.CONTEXT_TOTAL_TOKEN_BUDGET,
            "role_anchor_tokens": config.CONTEXT_ROLE_ANCHOR_TOKENS,
            "short_term_buffer_l": config.SHORT_TERM_BUFFER_L,
            "short_term_tokens": config.CONTEXT_SHORT_TERM_TOKENS,
            "memory_block_tokens": config.MEMORY_BLOCK_TOKEN_BUDGET,
            "memory_retrieve_top_k": config.MEMORY_RETRIEVE_TOP_K,
            "memory_store": "sqlite_exact_vector_store",
            "community_memory_db_path": str(config.COMMUNITY_MEMORY_DB_PATH),
            "requires_embedding_memory": config.REQUIRE_EMBEDDING_MEMORY,
        },
    }
    with open(out_dir / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"Wrote experiment outputs to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
