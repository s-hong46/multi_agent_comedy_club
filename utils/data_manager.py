"""In-memory run data with optional SQLite history."""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

import config

if config.ENABLE_SQLITE_HISTORY:
    from utils.database import db_manager
else:
    db_manager = None


class DataManager:
    """Store the active run in memory and mirror it to SQLite when enabled."""

    def __init__(self, data_dir: str = "data") -> None:
        self.data_dir = data_dir
        self.agents_file = os.path.join(data_dir, "agents.json")
        self.events: List[Dict[str, Any]] = []
        self.rounds: List[Dict[str, Any]] = []
        self.agents_state: Dict[str, Any] = {}
        self.current_session_id: Optional[int] = None

        if db_manager:
            print("Memory mode: data also saved to SQLite database")
        else:
            print("Memory mode: SQLite history disabled")

    def init_session(self, session_name: Optional[str] = None) -> int:
        """Start an optional history session."""

        if db_manager is None:
            self.current_session_id = None
            return 0
        self.current_session_id = db_manager.create_session(session_name)
        print(f"Database session initialized: {self.current_session_id}")
        return self.current_session_id

    def end_session(self) -> None:
        """End the optional history session."""

        if db_manager and self.current_session_id:
            db_manager.end_session(self.current_session_id)
            print(f"Database session ended: {self.current_session_id}")
            self.current_session_id = None

    def load_agents(self) -> Dict[str, Any]:
        """Load the fixed agent configuration."""

        if os.path.exists(self.agents_file):
            with open(self.agents_file, "r", encoding="utf-8") as file:
                return json.load(file)
        return {}

    def save_agents(self, agents: Dict[str, Any] | None = None) -> None:
        """Store runtime agent state in memory."""

        self.agents_state = agents or self.agents_state

    def load_events(self) -> List[Dict[str, Any]]:
        """Return in-memory events."""

        return self.events

    def save_events(self, events: List[Dict[str, Any]]) -> None:
        """Replace in-memory events."""

        self.events = events

    def append_event(self, event: Dict[str, Any]) -> None:
        """Append one event and mirror it to SQLite when enabled."""

        if not event.get("timestamp"):
            event["timestamp"] = datetime.now().isoformat()
        self.events.append(event)

        if db_manager and self.current_session_id and event.get("round"):
            try:
                db_manager.save_event(self.current_session_id, event.get("round"), event)
            except Exception as exc:
                print(f"Warning: Failed to save event to database: {exc}")

    def load_rounds(self) -> List[Dict[str, Any]]:
        """Return in-memory round summaries."""

        return self.rounds

    def save_rounds(self, rounds: List[Dict[str, Any]]) -> None:
        """Replace in-memory round summaries."""

        self.rounds = rounds

    def append_round(self, round_data: Dict[str, Any]) -> None:
        """Append one round summary and mirror it to SQLite when enabled."""

        if not round_data.get("timestamp"):
            round_data["timestamp"] = datetime.now().isoformat()
        self.rounds.append(round_data)

        if db_manager and self.current_session_id and round_data.get("round"):
            try:
                db_manager.save_round(self.current_session_id, round_data.get("round"), round_data)
            except Exception as exc:
                print(f"Warning: Failed to save round to database: {exc}")

    def complete_round(self, round_number: int, duration_seconds: float) -> None:
        """Mark one round complete in SQLite when enabled."""

        if db_manager and self.current_session_id:
            try:
                db_manager.complete_round(self.current_session_id, round_number, duration_seconds)
            except Exception as exc:
                print(f"Warning: Failed to complete round in database: {exc}")

    def save_round_agents(self, round_number: int, agents_data: Dict[str, Any]) -> None:
        """Save an agent snapshot in SQLite when enabled."""

        if db_manager and self.current_session_id:
            try:
                db_manager.save_agent_snapshot(self.current_session_id, round_number, agents_data)
            except Exception as exc:
                print(f"Warning: Failed to save agent snapshot to database: {exc}")

    def reset_data(self) -> None:
        """Reset in-memory run data."""

        self.events = []
        self.rounds = []
        self.agents_state = {}

    def clear_all_data(self) -> None:
        """Clear in-memory run data."""

        self.reset_data()
        print("All data cleared from memory")


if os.path.dirname(__file__).endswith("utils"):
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
else:
    data_dir = "data"

data_manager = DataManager(data_dir)
