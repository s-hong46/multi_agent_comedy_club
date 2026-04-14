"""Event type definitions aligned with the paper's event-log format."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid


class EventType(Enum):
    MODERATOR_TOPIC = "moderator_topic"
    PERFORMANCE = "performance"
    CRITIC_REVIEW = "critic_review"
    NETWORK_POST = "network_post"
    FREE_DIALOGUE = "free_dialogue"
    ROUND_COMPLETE = "round_complete"
    MEMORY_WRITEBACK = "memory_writeback"


class Event:
    @staticmethod
    def _base(
        event_type: str,
        round_num: int,
        author: str,
        content: Any,
        *,
        mentions: Optional[List[str]] = None,
        reply_to: Optional[str] = None,
        reply_to_thread_id: Optional[str] = None,
        thread_id: Optional[str] = None,
        parent_id: Optional[str] = None,
        **extra: Any,
    ) -> Dict[str, Any]:
        event = {
            "event_id": str(uuid.uuid4()),
            "type": event_type,
            "round": round_num,
            "timestamp": datetime.now().isoformat(),
            "author": author,
            "content": content,
            "mentions": mentions or [],
            "replyTo": reply_to,
            "replyToThreadId": reply_to_thread_id,
            "thread_id": thread_id,
            "parent_id": parent_id,
        }
        event.update(extra)
        return event

    @staticmethod
    def create_moderator_topic(round_num: int, moderator_name: str, topic: str, description: str) -> Dict[str, Any]:
        return Event._base(
            EventType.MODERATOR_TOPIC.value,
            round_num,
            moderator_name,
            f"{topic}: {description}" if description else topic,
            topic=topic,
            description=description,
        )

    @staticmethod
    def create_performance(
        round_num: int,
        performer_name: str,
        topic: str,
        title: str,
        monologue: str,
        summary: str,
        order_index: int,
    ) -> Dict[str, Any]:
        return Event._base(
            EventType.PERFORMANCE.value,
            round_num,
            performer_name,
            monologue,
            performer=performer_name,
            topic=topic,
            title=title,
            summary=summary,
            order_index=order_index,
            material=[{"type": "monologue", "text": monologue, "timing": 0}],
        )

    @staticmethod
    def create_critic_review(
        round_num: int,
        critic_name: str,
        performer_name: str,
        review_text: str,
        rating: float,
        sentiment: str,
        strengths: List[str],
        weaknesses: List[str],
        advice: str,
        *,
        thread_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        thread_id = thread_id or str(uuid.uuid4())
        return Event._base(
            EventType.CRITIC_REVIEW.value,
            round_num,
            critic_name,
            review_text,
            mentions=[performer_name],
            thread_id=thread_id,
            critic=critic_name,
            performer=performer_name,
            review=review_text,
            rating=rating,
            sentiment=sentiment,
            strengths=strengths,
            weaknesses=weaknesses,
            advice=advice,
        )

    @staticmethod
    def create_network_post(
        round_num: int,
        agent_name: str,
        content: str,
        post_type: str,
        *,
        mentions: Optional[List[str]] = None,
        reply_to: Optional[str] = None,
        reply_to_thread_id: Optional[str] = None,
        thread_id: Optional[str] = None,
        parent_id: Optional[str] = None,
        performer: Optional[str] = None,
    ) -> Dict[str, Any]:
        return Event._base(
            EventType.NETWORK_POST.value,
            round_num,
            agent_name,
            content,
            mentions=mentions,
            reply_to=reply_to,
            reply_to_thread_id=reply_to_thread_id,
            thread_id=thread_id,
            parent_id=parent_id,
            agent=agent_name,
            post_type=post_type,
            performer=performer,
        )

    @staticmethod
    def create_free_dialogue(
        round_num: int,
        agent_name: str,
        agent_role: str,
        dialogue_type: str,
        content: str,
        *,
        mentions: Optional[List[str]] = None,
        reply_to: Optional[str] = None,
        reply_to_thread_id: Optional[str] = None,
        thread_id: Optional[str] = None,
        parent_id: Optional[str] = None,
        willingness: Optional[float] = None,
    ) -> Dict[str, Any]:
        return Event._base(
            EventType.FREE_DIALOGUE.value,
            round_num,
            agent_name,
            content,
            mentions=mentions,
            reply_to=reply_to,
            reply_to_thread_id=reply_to_thread_id,
            thread_id=thread_id,
            parent_id=parent_id,
            agent=agent_name,
            role=agent_role,
            dialogue_type=dialogue_type,
            willingness=willingness,
        )

    @staticmethod
    def create_memory_writeback(round_num: int, memory_count: int) -> Dict[str, Any]:
        return Event._base(
            EventType.MEMORY_WRITEBACK.value,
            round_num,
            "memory_store",
            f"Wrote {memory_count} curated reception items to community memory.",
            memory_count=memory_count,
        )

    @staticmethod
    def create_round_complete(round_num: int, topic: str, condition: str, events_count: int, memory_items: int) -> Dict[str, Any]:
        return Event._base(
            EventType.ROUND_COMPLETE.value,
            round_num,
            "system",
            f"Round {round_num} complete.",
            topic=topic,
            condition=condition,
            events_count=events_count,
            memory_items=memory_items,
        )
