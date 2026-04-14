"""SQLite persistence for optional run history."""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional


class DatabaseManager:
    """Manage optional SQLite history tables."""

    def __init__(self, db_path: str = "data/simulation_history.db") -> None:
        db_dir = os.path.dirname(db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)

        self.db_path = db_path
        self.conn: sqlite3.Connection | None = None
        self._init_database()

    def _init_database(self) -> None:
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        cursor = self.conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_name TEXT,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                total_rounds INTEGER DEFAULT 0,
                status TEXT DEFAULT 'running'
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS rounds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                round_number INTEGER NOT NULL,
                topic TEXT,
                topic_description TEXT,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                duration_seconds REAL,
                events_count INTEGER DEFAULT 0,
                performers_count INTEGER DEFAULT 0,
                FOREIGN KEY (session_id) REFERENCES sessions(id),
                UNIQUE(session_id, round_number)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                round_number INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                event_data TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id),
                FOREIGN KEY (round_number) REFERENCES rounds(round_number)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                round_number INTEGER NOT NULL,
                agent_name TEXT NOT NULL,
                agent_role TEXT NOT NULL,
                agent_data TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id),
                FOREIGN KEY (round_number) REFERENCES rounds(round_number)
            )
            """
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_session_round ON events(session_id, round_number)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_agent_snapshots_session_round "
            "ON agent_snapshots(session_id, round_number)"
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_rounds_session ON rounds(session_id)")
        self.conn.commit()
        print(f"Database initialized: {self.db_path}")

    def _cursor(self) -> sqlite3.Cursor:
        if self.conn is None:
            raise RuntimeError("Database connection is closed")
        return self.conn.cursor()

    def create_session(self, session_name: Optional[str] = None) -> int:
        if not session_name:
            session_name = f"Session {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        cursor = self._cursor()
        cursor.execute(
            """
            INSERT INTO sessions (session_name, started_at, status)
            VALUES (?, ?, ?)
            """,
            (session_name, datetime.now().isoformat(), "running"),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def end_session(self, session_id: int) -> None:
        cursor = self._cursor()
        cursor.execute(
            """
            UPDATE sessions
            SET ended_at = ?, status = 'completed'
            WHERE id = ?
            """,
            (datetime.now().isoformat(), session_id),
        )
        cursor.execute("SELECT COUNT(*) FROM rounds WHERE session_id = ?", (session_id,))
        total_rounds = cursor.fetchone()[0]
        cursor.execute("UPDATE sessions SET total_rounds = ? WHERE id = ?", (total_rounds, session_id))
        self.conn.commit()

    def save_round(self, session_id: int, round_number: int, round_data: Dict[str, Any]) -> None:
        cursor = self._cursor()
        cursor.execute(
            """
            SELECT id FROM rounds
            WHERE session_id = ? AND round_number = ?
            """,
            (session_id, round_number),
        )
        existing = cursor.fetchone()

        if existing:
            cursor.execute(
                """
                UPDATE rounds
                SET topic = ?, topic_description = ?, started_at = ?, events_count = ?, performers_count = ?
                WHERE session_id = ? AND round_number = ?
                """,
                (
                    round_data.get("topic"),
                    round_data.get("topic_description"),
                    round_data.get("timestamp", datetime.now().isoformat()),
                    round_data.get("events_count", 0),
                    round_data.get("performers_count", 0),
                    session_id,
                    round_number,
                ),
            )
        else:
            cursor.execute(
                """
                INSERT INTO rounds
                (session_id, round_number, topic, topic_description, started_at, events_count, performers_count)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    round_number,
                    round_data.get("topic"),
                    round_data.get("topic_description"),
                    round_data.get("timestamp", datetime.now().isoformat()),
                    round_data.get("events_count", 0),
                    round_data.get("performers_count", 0),
                ),
            )
        self.conn.commit()

    def complete_round(self, session_id: int, round_number: int, duration_seconds: float) -> None:
        cursor = self._cursor()
        cursor.execute(
            """
            UPDATE rounds
            SET ended_at = ?, duration_seconds = ?
            WHERE session_id = ? AND round_number = ?
            """,
            (datetime.now().isoformat(), duration_seconds, session_id, round_number),
        )
        self.conn.commit()

    def save_event(self, session_id: int, round_number: int, event: Dict[str, Any]) -> None:
        cursor = self._cursor()
        cursor.execute(
            """
            INSERT INTO events (session_id, round_number, event_type, event_data, timestamp)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                session_id,
                round_number,
                event.get("type"),
                json.dumps(event, ensure_ascii=False),
                event.get("timestamp", datetime.now().isoformat()),
            ),
        )
        self.conn.commit()

    def save_agent_snapshot(self, session_id: int, round_number: int, agents_data: Dict[str, Any]) -> None:
        cursor = self._cursor()
        timestamp = datetime.now().isoformat()
        cursor.execute(
            "DELETE FROM agent_snapshots WHERE session_id = ? AND round_number = ?",
            (session_id, round_number),
        )

        for role in ["performers", "critics", "audience"]:
            for agent in agents_data.get(role, []):
                cursor.execute(
                    """
                    INSERT INTO agent_snapshots
                    (session_id, round_number, agent_name, agent_role, agent_data, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session_id,
                        round_number,
                        agent.get("name"),
                        role[:-1] if role.endswith("s") else role,
                        json.dumps(agent, ensure_ascii=False),
                        timestamp,
                    ),
                )

        moderator = agents_data.get("moderator")
        if moderator:
            cursor.execute(
                """
                INSERT INTO agent_snapshots
                (session_id, round_number, agent_name, agent_role, agent_data, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    round_number,
                    moderator.get("name"),
                    "moderator",
                    json.dumps(moderator, ensure_ascii=False),
                    timestamp,
                ),
            )
        self.conn.commit()

    def get_sessions(self, limit: int = 100) -> List[Dict[str, Any]]:
        cursor = self._cursor()
        cursor.execute("SELECT * FROM sessions ORDER BY started_at DESC LIMIT ?", (limit,))
        return [dict(row) for row in cursor.fetchall()]

    def delete_session(self, session_id: int) -> None:
        cursor = self._cursor()
        cursor.execute("DELETE FROM agent_snapshots WHERE session_id = ?", (session_id,))
        cursor.execute("DELETE FROM events WHERE session_id = ?", (session_id,))
        cursor.execute("DELETE FROM rounds WHERE session_id = ?", (session_id,))
        cursor.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        self.conn.commit()

    def get_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        cursor = self._cursor()
        cursor.execute("SELECT * FROM sessions WHERE id = ?", (session_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def get_rounds(self, session_id: int) -> List[Dict[str, Any]]:
        cursor = self._cursor()
        cursor.execute(
            """
            SELECT * FROM rounds
            WHERE session_id = ?
            ORDER BY round_number ASC
            """,
            (session_id,),
        )
        return [dict(row) for row in cursor.fetchall()]

    def get_round_events(self, session_id: int, round_number: int) -> List[Dict[str, Any]]:
        cursor = self._cursor()
        cursor.execute(
            """
            SELECT event_data FROM events
            WHERE session_id = ? AND round_number = ?
            ORDER BY timestamp ASC
            """,
            (session_id, round_number),
        )
        events = []
        for row in cursor.fetchall():
            try:
                events.append(json.loads(row[0]))
            except Exception as exc:
                print(f"Warning: Failed to parse event data: {exc}")
        return events

    def get_round_agents(self, session_id: int, round_number: int) -> Dict[str, Any]:
        cursor = self._cursor()
        cursor.execute(
            """
            SELECT agent_role, agent_data FROM agent_snapshots
            WHERE session_id = ? AND round_number = ?
            ORDER BY agent_role, agent_name
            """,
            (session_id, round_number),
        )
        agents_data: Dict[str, Any] = {
            "performers": [],
            "critics": [],
            "audience": [],
            "moderator": None,
        }
        for role, agent_json in cursor.fetchall():
            agent = json.loads(agent_json)
            if role == "performer":
                agents_data["performers"].append(agent)
            elif role == "critic":
                agents_data["critics"].append(agent)
            elif role == "audience":
                agents_data["audience"].append(agent)
            elif role == "moderator":
                agents_data["moderator"] = agent
        return agents_data

    def close(self) -> None:
        if self.conn:
            self.conn.close()
            self.conn = None


if os.path.dirname(__file__).endswith("utils"):
    db_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
else:
    db_dir = "data"

db_path = os.path.join(db_dir, "simulation_history.db")
db_manager = DatabaseManager(db_path)
