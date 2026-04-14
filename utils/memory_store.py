from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import config
from utils.ai_client import ai_client
from utils.text_utils import approx_token_count, cosine_similarity, normalize_whitespace, truncate_to_token_budget


@dataclass
class MemoryItem:
    text: str
    metadata: Dict[str, Any]
    importance: float
    round_index: int
    item_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    embedding: List[float] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


class CommunityMemoryStore:
    """SQLite-backed exact vector store for cross-round community memory."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = str(db_path or config.COMMUNITY_MEMORY_DB_PATH)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._init_db()

    def _init_db(self) -> None:
        with self._lock:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS community_memory (
                    item_id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    importance REAL NOT NULL,
                    round_index INTEGER NOT NULL,
                    embedding TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_memory_round ON community_memory(round_index)")
            self.conn.commit()

    @property
    def items(self) -> List[MemoryItem]:
        with self._lock:
            rows = self.conn.execute("SELECT * FROM community_memory").fetchall()
        return [self._row_to_item(row) for row in rows]

    def clear(self) -> None:
        with self._lock:
            self.conn.execute("DELETE FROM community_memory")
            self.conn.commit()

    def ensure_embeddings_available(self) -> None:
        embedding = ai_client.embedding("embedding health check")
        if not embedding:
            raise RuntimeError(
                "Embedding-based memory is required for the paper sandbox. "
                "Set AZURE_OPENAI_EMBEDDING_DEPLOYMENT or provide an embedding client."
            )

    def _embed(self, text: str) -> List[float]:
        embedding = ai_client.embedding(text)
        if not embedding:
            raise RuntimeError(
                "Embedding generation returned no vector. "
                "The paper sandbox does not fall back to lexical similarity."
            )
        return [float(value) for value in embedding]

    def add_item(self, text: str, metadata: Dict[str, Any], importance: float, round_index: int) -> Optional[MemoryItem]:
        text = normalize_whitespace(text)
        if not text:
            return None
        item = MemoryItem(
            text=text,
            metadata=metadata,
            importance=max(0.0, min(1.0, float(importance))),
            round_index=round_index,
            embedding=self._embed(text),
        )
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO community_memory
                (item_id, text, metadata, importance, round_index, embedding, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.item_id,
                    item.text,
                    json.dumps(item.metadata, ensure_ascii=False),
                    item.importance,
                    item.round_index,
                    json.dumps(item.embedding),
                    item.created_at,
                ),
            )
            self.conn.commit()
        return item

    def query(self, query_text: str, current_round: int, k: int | None = None) -> List[Tuple[MemoryItem, float]]:
        query_text = normalize_whitespace(query_text)
        if not query_text:
            return []
        k = k or config.MEMORY_RETRIEVE_TOP_K

        with self._lock:
            rows = self.conn.execute(
                """
                SELECT * FROM community_memory
                WHERE round_index < ?
                """,
                (current_round,),
            ).fetchall()
        if not rows:
            return []

        query_embedding = self._embed(query_text)
        scored: List[Tuple[MemoryItem, float]] = []
        for row in rows:
            item = self._row_to_item(row)
            sim = cosine_similarity(query_embedding, item.embedding)
            age = max(0, current_round - item.round_index)
            recency = 1.0 / (1.0 + age)
            score = config.MEMORY_LAMBDA * sim + (1.0 - config.MEMORY_LAMBDA) * item.importance + config.MEMORY_GAMMA * recency
            scored.append((item, score))
        scored.sort(key=lambda value: (-value[1], value[0].item_id))
        return scored[:k]

    def build_memory_block(self, query_text: str, current_round: int, budget: int | None = None) -> str:
        budget = budget or config.MEMORY_BLOCK_TOKEN_BUDGET
        selected = self.query(query_text, current_round=current_round, k=config.MEMORY_RETRIEVE_TOP_K)
        lines: List[str] = []
        running = 0
        for item, score in selected:
            performer = item.metadata.get("target_performer") or "general"
            role = item.metadata.get("source_type", "memory")
            line = f"[Round {item.round_index} | {role} | target={performer} | score={score:.3f}] {truncate_to_token_budget(item.text, 120)}"
            cost = approx_token_count(line)
            if lines and running + cost > budget:
                break
            if not lines and cost > budget:
                lines.append(truncate_to_token_budget(line, budget))
                break
            lines.append(line)
            running += cost
        return "\n".join(lines)

    def to_dict(self) -> List[Dict[str, Any]]:
        return [
            {
                "item_id": item.item_id,
                "text": item.text,
                "metadata": item.metadata,
                "importance": item.importance,
                "round_index": item.round_index,
                "created_at": item.created_at,
                "embedding_dim": len(item.embedding),
            }
            for item in self.items
        ]

    @staticmethod
    def _row_to_item(row: sqlite3.Row) -> MemoryItem:
        return MemoryItem(
            item_id=row["item_id"],
            text=row["text"],
            metadata=json.loads(row["metadata"]),
            importance=float(row["importance"]),
            round_index=int(row["round_index"]),
            embedding=[float(value) for value in json.loads(row["embedding"])],
            created_at=row["created_at"],
        )
