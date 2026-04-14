"""Audit discussion messages for off-topic drift and low-information feedback.

This reproduces the LLM-assisted prevalence audit described in the rebuttal.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import config
from utils.ai_client import ai_client


def audit_round(topic: str, description: str, messages: list[dict]) -> dict:
    transcript = []
    for message in messages:
        transcript.append(
            {
                "message_id": message.get("timestamp"),
                "speaker": message.get("author"),
                "role": message.get("role") or message.get("type"),
                "content": message.get("content") or message.get("review") or "",
            }
        )
    prompt = f"""You are auditing a stand-up comedy discussion transcript.

Round topic:
- title: {topic}
- description: {description}

Label each message in context when applicable:
- off_topic_drift: the message shifts the thread away from the round topic or performance discussion into unrelated broad debate
- low_information_feedback: the message is affective but provides almost no substantive reaction or guidance

Return JSON:
{{
  "labels": [
    {{"message_id": "...", "off_topic_drift": false, "low_information_feedback": true}},
    ...
  ]
}}

Transcript:
{json.dumps(transcript, ensure_ascii=False)}
"""
    return ai_client.chat_completion_json(
        [
            {"role": "system", "content": "You audit discussion transcripts for two predefined failure behaviors. Output valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        deployment=config.AZURE_OPENAI_AUDIT_DEPLOYMENT,
        temperature=config.TEMPERATURE_AUDIT,
        max_tokens=config.ROLE_MAX_TOKENS["audit"],
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("events_json", type=str)
    parser.add_argument("--output", type=str, default="audit_results.json")
    args = parser.parse_args()

    payload = json.load(open(args.events_json, "r", encoding="utf-8"))
    events = payload.get("events", payload)
    rounds = {}
    for event in events:
        if event.get("type") not in {"critic_review", "network_post", "free_dialogue"}:
            continue
        rounds.setdefault(event.get("round"), []).append(event)

    outputs = []
    total = Counter()
    for round_id, round_events in sorted(rounds.items()):
        topic_event = next((e for e in events if e.get("round") == round_id and e.get("type") == "moderator_topic"), {})
        result = audit_round(topic_event.get("topic", ""), topic_event.get("description", ""), round_events)
        outputs.append({"round": round_id, "result": result})
        for row in result.get("labels", []):
            total["messages"] += 1
            if row.get("off_topic_drift"):
                total["off_topic_drift"] += 1
            if row.get("low_information_feedback"):
                total["low_information_feedback"] += 1

    summary = {
        "messages": total["messages"],
        "off_topic_drift": total["off_topic_drift"],
        "low_information_feedback": total["low_information_feedback"],
        "off_topic_rate": (total["off_topic_drift"] / total["messages"]) if total["messages"] else 0,
        "low_info_rate": (total["low_information_feedback"] / total["messages"]) if total["messages"] else 0,
    }
    out = {"summary": summary, "rounds": outputs}
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
