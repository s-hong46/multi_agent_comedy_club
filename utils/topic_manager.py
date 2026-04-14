from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import config


class TopicManager:
    """Load the fixed paper topic list bundled with the artifact."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or config.FIXED_TOPIC_LIST_PATH

    def load_topics(self) -> List[Dict[str, str]]:
        if not self.path.exists():
            raise FileNotFoundError(f"Missing fixed topic list: {self.path}")
        with open(self.path, "r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            raise ValueError("Fixed topic list must be a JSON array.")
        topics = []
        for index, item in enumerate(data, start=1):
            if not isinstance(item, dict) or not item.get("topic"):
                raise ValueError(f"Invalid fixed topic at index {index}.")
            topics.append(
                {
                    "topic": str(item["topic"]).strip(),
                    "description": str(item.get("description", "")).strip(),
                }
            )
        return topics

    def ensure_topics(self, total_rounds: int, moderator_persona: str = "") -> List[Dict[str, str]]:
        topics = self.load_topics()
        if len(topics) < total_rounds:
            raise ValueError(
                f"Fixed topic list has {len(topics)} topics but {total_rounds} rounds were requested."
            )
        return topics[:total_rounds]
