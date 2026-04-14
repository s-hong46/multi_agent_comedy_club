from __future__ import annotations

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import config
from models.agent import Agent, Audience, Critic, Moderator, Performer
from models.event import Event, EventType
from prompts import critic_review, free_dialogue, memory_writeback, network_post, performance
from sandbox.context import BoundedContextBuilder
from sandbox.protocol import SandboxCondition, discussion_order_index, normalize_condition, validate_roster
from utils.ai_client import ai_client
from utils.data_manager import data_manager
from utils.memory_store import CommunityMemoryStore
from utils.persona import apply_fixed_persona, compose_persona_card
from utils.text_utils import normalize_whitespace, truncate_to_token_budget
from utils.topic_manager import TopicManager


class SimulationState(Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"


@dataclass
class RoundTopic:
    topic: str
    description: str


class SimulationEngine:
    def __init__(self) -> None:
        self.state = SimulationState.IDLE
        self.current_round = 0
        self.current_step = 0
        self.idle_steps = 0
        self.condition = config.SIMULATION_CONDITION
        self.total_rounds = config.TOTAL_ROUNDS
        self.speed = config.DEFAULT_SPEED

        self.performers: List[Performer] = []
        self.critics: List[Critic] = []
        self.audience: List[Audience] = []
        self.moderator: Optional[Moderator] = None
        self.all_agents: List[Agent] = []

        self.current_topic = ""
        self.current_topic_description = ""
        self.current_performances: List[Dict[str, Any]] = []
        self.topic_list: List[RoundTopic] = []
        self.memory_store = CommunityMemoryStore()
        self.context_builder = BoundedContextBuilder(self.memory_store)
        self.topic_manager = TopicManager()
        self.persona_cards: Dict[str, str] = {}

        self.pause_flag = False
        self.stop_flag = False
        self.thread: Optional[threading.Thread] = None
        self.event_callbacks = []
        self.round_start_time: Optional[float] = None

    # --- lifecycle ---
    def register_event_callback(self, callback) -> None:
        self.event_callbacks.append(callback)

    def emit_event(self, event: Dict[str, Any]) -> None:
        event.setdefault("condition", self.condition)
        event.setdefault("step", self.current_step)
        data_manager.append_event(event)
        for callback in self.event_callbacks:
            callback(event)

    def load_agents(self) -> None:
        self.performers = []
        self.critics = []
        self.audience = []
        self.moderator = None
        self.all_agents = []

        agents_data = data_manager.load_agents()
        for row in agents_data.get("performers", []):
            self.performers.append(Performer(apply_fixed_persona(row)))
        for row in agents_data.get("critics", []):
            self.critics.append(Critic(apply_fixed_persona(row)))
        for row in agents_data.get("audience", []):
            self.audience.append(Audience(apply_fixed_persona(row)))
        if agents_data.get("moderator"):
            self.moderator = Moderator(apply_fixed_persona(agents_data["moderator"]))
        self.all_agents = self.performers + self.critics + self.audience + ([self.moderator] if self.moderator else [])
        if config.STRICT_PAPER_ROSTER:
            validate_roster(self.performers, self.critics, self.audience, self.moderator)
        self.persona_cards = {agent.name: compose_persona_card(agent, self.all_agents) for agent in self.all_agents}

    def save_agents(self) -> None:
        payload = {
            "performers": [p.to_dict() for p in self.performers],
            "critics": [c.to_dict() for c in self.critics],
            "audience": [a.to_dict() for a in self.audience],
            "moderator": self.moderator.to_dict() if self.moderator else {},
        }
        data_manager.save_agents(payload)

    def _ensure_topic_list(self) -> None:
        moderator_persona = self.persona_cards.get(self.moderator.name, "") if self.moderator else ""
        raw = self.topic_manager.ensure_topics(self.total_rounds, moderator_persona)
        self.topic_list = [RoundTopic(topic=item["topic"], description=item.get("description", "")) for item in raw[: self.total_rounds]]

    def start(self, condition: Optional[str] = None, total_rounds: Optional[int] = None, session_name: Optional[str] = None) -> None:
        if self.state not in {SimulationState.IDLE, SimulationState.STOPPED}:
            raise ValueError("Simulation can only start from IDLE or STOPPED")
        self.reset(runtime_only=True)
        data_manager.reset_data()
        self.condition = normalize_condition(condition or self.condition).value
        self.total_rounds = total_rounds or self.total_rounds or config.TOTAL_ROUNDS
        self._ensure_embedding_memory_if_needed()

        self.load_agents()
        self.save_agents()
        self._ensure_topic_list()
        data_manager.init_session(session_name or f"ComedyClub {self.condition} {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        self.state = SimulationState.RUNNING
        self.pause_flag = False
        self.stop_flag = False
        self.thread = threading.Thread(target=self._simulation_loop, daemon=True)
        self.thread.start()

    def run_sync(self, condition: Optional[str] = None, total_rounds: Optional[int] = None, session_name: Optional[str] = None) -> Dict[str, Any]:
        if self.state == SimulationState.RUNNING:
            raise ValueError("Simulation already running")
        self.reset(runtime_only=True)
        data_manager.reset_data()
        self.condition = normalize_condition(condition or self.condition).value
        self.total_rounds = total_rounds or self.total_rounds or config.TOTAL_ROUNDS
        self._ensure_embedding_memory_if_needed()
        self.load_agents()
        self.save_agents()
        self._ensure_topic_list()
        data_manager.init_session(session_name or f"ComedyClub {self.condition} {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self.state = SimulationState.RUNNING
        self.pause_flag = False
        self.stop_flag = False
        self._simulation_loop()
        return self.get_status()

    def pause(self) -> None:
        if self.state != SimulationState.RUNNING:
            raise ValueError("Can only pause a running simulation")
        self.pause_flag = True
        self.state = SimulationState.PAUSED

    def resume(self) -> None:
        if self.state != SimulationState.PAUSED:
            raise ValueError("Can only resume a paused simulation")
        self.pause_flag = False
        self.state = SimulationState.RUNNING

    def stop(self) -> None:
        if self.state not in {SimulationState.RUNNING, SimulationState.PAUSED}:
            raise ValueError("Can only stop a running or paused simulation")
        self.stop_flag = True
        self.state = SimulationState.STOPPED

    def reset(self, runtime_only: bool = False) -> None:
        if self.thread and self.thread.is_alive() and not runtime_only:
            self.stop_flag = True
            self.thread.join(timeout=5)
        self.state = SimulationState.IDLE
        self.current_round = 0
        self.current_step = 0
        self.idle_steps = 0
        self.current_topic = ""
        self.current_topic_description = ""
        self.current_performances = []
        self.pause_flag = False
        self.stop_flag = False
        self.memory_store.clear()
        if not runtime_only:
            data_manager.reset_data()

    # --- helpers ---
    def _ensure_embedding_memory_if_needed(self) -> None:
        if self.condition == SandboxCondition.DISCUSSION.value and config.REQUIRE_EMBEDDING_MEMORY:
            self.memory_store.ensure_embeddings_available()

    def _simulation_loop(self) -> None:
        try:
            for round_idx in range(1, self.total_rounds + 1):
                if self.stop_flag:
                    break
                while self.pause_flag and not self.stop_flag:
                    time.sleep(0.25)
                if self.stop_flag:
                    break

                self.current_round = round_idx
                self.current_step = 0
                self.idle_steps = 0
                self.round_start_time = time.time()
                self.current_performances = []

                topic = self.topic_list[round_idx - 1]
                self.current_topic = topic.topic
                self.current_topic_description = topic.description
                self._phase_topic_release(topic)
                self._phase_performances()

                if self.condition == SandboxCondition.DISCUSSION.value:
                    self._phase_critic_reviews()
                    self._phase_audience_posts()
                    self._phase_free_dialogue()
                    written = self._write_back_memory()
                    self.emit_event(Event.create_memory_writeback(self.current_round, written))

                self._save_round()
                if not self.stop_flag:
                    time.sleep(self.speed)
        finally:
            self.state = SimulationState.STOPPED
            if data_manager.current_session_id:
                data_manager.end_session()

    def _phase_topic_release(self, topic: RoundTopic) -> None:
        moderator_name = self.moderator.name if self.moderator else "Host"
        self.emit_event(Event.create_moderator_topic(self.current_round, moderator_name, topic.topic, topic.description))
        if self.moderator:
            self.moderator.topics_announced += 1
        self.save_agents()

    def _performer_memory_query(self, performer: Performer) -> str:
        persona = self.persona_cards.get(performer.name, performer.full_narrative or performer.description)
        return f"topic: {self.current_topic}\nperformer: {performer.name}\npersona: {persona}\nrole: performer"

    def _performer_role_anchors(self, performer: Performer, order_index: int) -> str:
        return "\n".join(
            [
                f"topic={self.current_topic}",
                f"topic_description={self.current_topic_description}",
                f"performer={performer.name}",
                f"fixed_order_index={order_index}",
                f"condition={self.condition}",
                "phase=performance",
                "within_round_revision=false",
            ]
        )

    def _phase_performances(self) -> None:
        for order_index, performer in enumerate(self.performers, start=1):
            bounded_context = self.context_builder.build(
                role_anchors=self._performer_role_anchors(performer, order_index),
                short_term_events=(),
                memory_query=self._performer_memory_query(performer),
                current_round=self.current_round,
                include_memory=True,
            )
            prompt = performance.generate_performance_prompt(
                performer_name=performer.name,
                performer_persona_card=self.persona_cards.get(performer.name, performer.full_narrative or performer.description),
                topic=self.current_topic,
                topic_description=self.current_topic_description,
                round_number=self.current_round,
                bounded_context_block=bounded_context.as_prompt_block(),
            )
            result = ai_client.chat_completion_json(
                [
                    {"role": "system", "content": performance.generate_performance_system_message()},
                    {"role": "user", "content": prompt},
                ],
                temperature=config.TEMPERATURE_PERFORMANCE,
                max_tokens=config.ROLE_MAX_TOKENS["performance"],
            )
            title = normalize_whitespace(result.get("title", f"{performer.name} on {self.current_topic}"))
            monologue = normalize_whitespace(result.get("monologue", ""))
            summary = normalize_whitespace(result.get("summary", ""))
            event = Event.create_performance(
                self.current_round,
                performer.name,
                self.current_topic,
                title,
                monologue,
                summary,
                order_index,
            )
            self.emit_event(event)
            performer.performances_given += 1
            self.current_performances.append(event)
            self.save_agents()
            if self.stop_flag:
                return
            time.sleep(self.speed)

    def _phase_critic_reviews(self) -> None:
        for perf in self.current_performances:
            for critic_agent in self.critics:
                role_anchors = "\n".join(
                    [
                        f"topic={self.current_topic}",
                        f"target_performer={perf['performer']}",
                        f"target_performance_title={perf.get('title', '')}",
                        "phase=critic_review",
                    ]
                )
                bounded_context = self.context_builder.build(
                    role_anchors=role_anchors,
                    short_term_events=[perf],
                    memory_query=self._discussion_memory_query(critic_agent, role_anchors),
                    current_round=self.current_round,
                    include_memory=config.ENABLE_MEMORY_FOR_DISCUSSION_AGENTS,
                )
                prompt = critic_review.generate_critic_review_prompt(
                    critic_name=critic_agent.name,
                    critic_persona_card=self.persona_cards.get(critic_agent.name, critic_agent.full_narrative or critic_agent.description),
                    performer_name=perf["performer"],
                    performance_title=perf.get("title", ""),
                    performance_text=truncate_to_token_budget(perf["content"], 900),
                    topic=self.current_topic,
                    round_number=self.current_round,
                    bounded_context_block=bounded_context.as_prompt_block(),
                )
                result = ai_client.chat_completion_json(
                    [
                        {"role": "system", "content": critic_review.generate_critic_review_system_message()},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=config.TEMPERATURE_REVIEW,
                    max_tokens=config.ROLE_MAX_TOKENS["critic_review"],
                )
                event = Event.create_critic_review(
                    self.current_round,
                    critic_agent.name,
                    perf["performer"],
                    normalize_whitespace(result.get("review", "")),
                    float(result.get("rating", 3.0)),
                    str(result.get("sentiment", "mixed")),
                    [normalize_whitespace(x) for x in result.get("strengths", [])[:3]],
                    [normalize_whitespace(x) for x in result.get("weaknesses", [])[:3]],
                    normalize_whitespace(result.get("advice", "")),
                )
                self.emit_event(event)
                critic_agent.reviews_written += 1
                critic_agent.speak_count += 1
                critic_agent.last_speak_step = 0
                self.save_agents()
                if self.stop_flag:
                    return
                time.sleep(self.speed)

    def _performance_summaries_text(self) -> str:
        lines = []
        for perf in self.current_performances:
            lines.append(
                f"- {perf['performer']} | {perf.get('title', '')}: {truncate_to_token_budget(perf.get('summary') or perf['content'], 120)}"
            )
        return "\n".join(lines)

    def _official_thread_index(self) -> str:
        rows = []
        for event in self._current_round_events():
            if event["type"] == EventType.CRITIC_REVIEW.value:
                rows.append(
                    f"- thread_id={event['thread_id']} | critic={event['critic']} | performer={event['performer']} | excerpt={truncate_to_token_budget(event['review'], 50)}"
                )
        return "\n".join(rows) if rows else "(none)"

    def _phase_audience_posts(self) -> None:
        perf_summaries = self._performance_summaries_text()
        official_index = self._official_thread_index()
        for audience_agent in self.audience:
            role_anchors = "\n".join(
                [
                    f"topic={self.current_topic}",
                    "phase=audience_post",
                    "available_official_threads=true",
                ]
            )
            bounded_context = self.context_builder.build(
                role_anchors=role_anchors,
                short_term_events=self._recent_global_events(),
                memory_query=self._discussion_memory_query(audience_agent, role_anchors),
                current_round=self.current_round,
                include_memory=config.ENABLE_MEMORY_FOR_DISCUSSION_AGENTS,
            )
            prompt = network_post.generate_audience_post_prompt(
                audience_name=audience_agent.name,
                audience_persona_card=self.persona_cards.get(audience_agent.name, audience_agent.full_narrative or audience_agent.description),
                topic=self.current_topic,
                round_number=self.current_round,
                performance_summaries=perf_summaries,
                official_thread_index=official_index,
                bounded_context_block=bounded_context.as_prompt_block(),
            )
            result = ai_client.chat_completion_json(
                [
                    {"role": "system", "content": network_post.generate_network_post_system_message()},
                    {"role": "user", "content": prompt},
                ],
                temperature=config.TEMPERATURE_AUDIENCE_POST,
                max_tokens=config.ROLE_MAX_TOKENS["audience_post"],
            )
            mentions = [m for m in result.get("mentions", []) if isinstance(m, str)]
            reply_to = result.get("replyTo") or None
            reply_to_thread_id = result.get("replyToThreadId") or None
            thread_id, parent_id = self._assign_thread(reply_to=reply_to, reply_to_thread_id=reply_to_thread_id)
            target_performer = result.get("targetPerformer") or self._detect_target_performer(result.get("content", ""), mentions)
            event = Event.create_network_post(
                self.current_round,
                audience_agent.name,
                normalize_whitespace(result.get("content", "")),
                str(result.get("postType", "reaction")),
                mentions=mentions,
                reply_to=reply_to,
                reply_to_thread_id=reply_to_thread_id,
                thread_id=thread_id,
                parent_id=parent_id,
                performer=target_performer,
            )
            self.emit_event(event)
            audience_agent.posts_made += 1
            audience_agent.speak_count += 1
            audience_agent.last_speak_step = 0
            self.save_agents()
            if self.stop_flag:
                return
            time.sleep(self.speed)

    def _current_round_events(self) -> List[Dict[str, Any]]:
        return [e for e in data_manager.load_events() if e.get("round") == self.current_round]

    def _recent_events_by_thread(self, thread_id: Optional[str]) -> List[Dict[str, Any]]:
        if not thread_id:
            return []
        return [e for e in self._current_round_events() if e.get("thread_id") == thread_id][-config.SHORT_TERM_BUFFER_L :]

    def _recent_global_events(self) -> List[Dict[str, Any]]:
        allowed = {
            EventType.CRITIC_REVIEW.value,
            EventType.NETWORK_POST.value,
            EventType.FREE_DIALOGUE.value,
        }
        return [e for e in self._current_round_events() if e.get("type") in allowed][-config.SHORT_TERM_BUFFER_L :]

    def _recent_event_by_author(self, author_name: str) -> Optional[Dict[str, Any]]:
        for event in reversed(self._current_round_events()):
            if event.get("author") == author_name:
                return event
        return None

    def _assign_thread(self, *, reply_to: Optional[str], reply_to_thread_id: Optional[str]) -> Tuple[str, Optional[str]]:
        if reply_to_thread_id:
            return reply_to_thread_id, reply_to_thread_id
        if reply_to:
            prior = self._recent_event_by_author(reply_to)
            if prior and prior.get("thread_id"):
                return prior["thread_id"], prior["thread_id"]
        return str(uuid.uuid4()), None

    def _select_relevant_thread_for_agent(self, agent: Agent) -> Optional[str]:
        recent = self._recent_global_events()
        for event in reversed(recent):
            if agent.name in (event.get("mentions") or []):
                return event.get("thread_id")
            if event.get("performer") == agent.name:
                return event.get("thread_id")
        return recent[-1].get("thread_id") if recent else None

    def _thread_role_anchors(self, thread_id: Optional[str]) -> str:
        anchors = [f"topic={self.current_topic}", "phase=free_dialogue", f"condition={self.condition}"]
        if thread_id:
            thread_events = self._recent_events_by_thread(thread_id)
            if thread_events:
                first = thread_events[0]
                if first.get("performer"):
                    anchors.append(f"target_performer={first['performer']}")
                anchors.append(f"thread_id={thread_id}")
        return "\n".join(anchors)

    def _discussion_memory_query(self, agent: Agent, role_anchors: str) -> str:
        persona = self.persona_cards.get(agent.name, getattr(agent, "full_narrative", "") or agent.description)
        return f"topic: {self.current_topic}\nrole_anchors: {role_anchors}\nagent: {agent.name}\nrole: {agent.role}\npersona: {persona}"

    def _dialogue_decision(self, agent: Agent) -> Optional[Dict[str, Any]]:
        thread_id = self._select_relevant_thread_for_agent(agent)
        role_anchors = self._thread_role_anchors(thread_id)
        short_term_events = self._recent_events_by_thread(thread_id) if thread_id else self._recent_global_events()
        bounded_context = self.context_builder.build(
            role_anchors=role_anchors,
            short_term_events=short_term_events,
            memory_query=self._discussion_memory_query(agent, role_anchors),
            current_round=self.current_round,
            include_memory=config.ENABLE_MEMORY_FOR_DISCUSSION_AGENTS,
        )
        prompt = free_dialogue.generate_free_dialogue_prompt(
            agent_name=agent.name,
            agent_role=agent.role,
            agent_persona_card=self.persona_cards.get(agent.name, getattr(agent, "full_narrative", "") or agent.description),
            topic=self.current_topic,
            bounded_context_block=bounded_context.as_prompt_block(),
            current_step=self.current_step,
        )
        result = ai_client.chat_completion_json(
            [
                {"role": "system", "content": free_dialogue.generate_free_dialogue_system_message()},
                {"role": "user", "content": prompt},
            ],
            temperature=config.TEMPERATURE_DIALOGUE,
            max_tokens=config.ROLE_MAX_TOKENS["free_dialogue"],
        )
        willingness = float(result.get("willingness", 0.0))
        return {
            "agent": agent,
            "thread_id_hint": thread_id,
            "willingness": willingness,
            "dialogueType": str(result.get("dialogueType", "comment")),
            "content": normalize_whitespace(result.get("content", "")),
            "mentions": [m for m in result.get("mentions", []) if isinstance(m, str)],
            "replyTo": result.get("replyTo") or None,
            "replyToThreadId": result.get("replyToThreadId") or None,
            "reasoning": normalize_whitespace(result.get("reasoning", "")),
        }

    def _phase_free_dialogue(self) -> None:
        free_dialogue_events = 0
        discussion_agents: List[Agent] = self.performers + self.critics + self.audience
        while free_dialogue_events < config.MAX_FREE_DIALOGUE_EVENTS and self.idle_steps < config.MAX_SILENT_STEPS and not self.stop_flag:
            while self.pause_flag and not self.stop_flag:
                time.sleep(0.25)
            if self.stop_flag:
                break
            with ThreadPoolExecutor(max_workers=config.MAX_PARALLEL_CALLS) as pool:
                futures = {pool.submit(self._dialogue_decision, agent): agent for agent in discussion_agents}
                outputs: List[Dict[str, Any]] = []
                for future in as_completed(futures):
                    outputs.append(future.result())
            admitted = [o for o in outputs if o and o["willingness"] >= config.DISCUSSION_WILLINGNESS_THRESHOLD and o["content"]]
            admitted.sort(key=lambda x: (-x["willingness"], discussion_order_index(x["agent"].name)))
            admitted = admitted[: config.DISCUSSION_KMAX]
            if not admitted:
                self.idle_steps += 1
                self.current_step += 1
                continue
            self.idle_steps = 0
            for item in admitted:
                reply_to = item["replyTo"]
                reply_to_thread_id = item["replyToThreadId"]
                thread_id, parent_id = self._assign_thread(reply_to=reply_to, reply_to_thread_id=reply_to_thread_id)
                event = Event.create_free_dialogue(
                    self.current_round,
                    item["agent"].name,
                    item["agent"].role,
                    item["dialogueType"],
                    item["content"],
                    mentions=item["mentions"],
                    reply_to=reply_to,
                    reply_to_thread_id=reply_to_thread_id,
                    thread_id=thread_id,
                    parent_id=parent_id,
                    willingness=item["willingness"],
                )
                self.emit_event(event)
                item["agent"].speak_count += 1
                item["agent"].last_speak_step = self.current_step
                free_dialogue_events += 1
                if free_dialogue_events >= config.MAX_FREE_DIALOGUE_EVENTS:
                    break
                if self.stop_flag:
                    break
            self.save_agents()
            self.current_step += 1
            if self.speed:
                time.sleep(self.speed)

    def _detect_target_performer(self, text: str, mentions: List[str]) -> Optional[str]:
        names = [p.name for p in self.performers]
        text_low = (text or "").lower()
        for name in names:
            if name.lower() in text_low or name in mentions:
                return name
        return None

    def _importance_score(self, event: Dict[str, Any]) -> float:
        text = normalize_whitespace(str(event.get("content") or event.get("review") or ""))
        score = 0.2
        if event.get("type") == EventType.CRITIC_REVIEW.value:
            score += 0.45
        if len(text.split()) >= 25:
            score += 0.15
        advice = event.get("advice") or ""
        if advice:
            score += 0.15
        cues = ["should", "need", "too", "works", "doesn't", "land", "pacing", "voice", "audience", "strong", "weak"]
        if any(cue in text.lower() for cue in cues):
            score += 0.15
        if event.get("mentions"):
            score += 0.05
        return max(0.0, min(1.0, score))

    def _threads_for_round(self) -> Dict[str, List[Dict[str, Any]]]:
        threads: Dict[str, List[Dict[str, Any]]] = {}
        for event in self._current_round_events():
            thread_id = event.get("thread_id")
            if thread_id:
                threads.setdefault(thread_id, []).append(event)
        for thread_id in threads:
            threads[thread_id].sort(key=lambda e: e.get("timestamp", ""))
        return threads

    def _summarize_thread(self, thread_id: str, events: List[Dict[str, Any]]) -> str:
        transcript = []
        for event in events[: config.SHORT_TERM_BUFFER_L * 2]:
            content = event.get("content") or event.get("review") or ""
            transcript.append(f"{event.get('author')} ({event.get('type')}): {truncate_to_token_budget(str(content), 80)}")
        prompt = memory_writeback.generate_thread_summary_prompt(
            self.current_topic,
            thread_id,
            "\n".join(transcript),
        )
        result = ai_client.chat_completion_json(
            [
                {"role": "system", "content": memory_writeback.generate_thread_summary_system_message()},
                {"role": "user", "content": prompt},
            ],
            temperature=config.TEMPERATURE_SUMMARY,
            max_tokens=config.ROLE_MAX_TOKENS["thread_summary"],
        )
        return normalize_whitespace(result.get("summary", ""))

    def _write_back_memory(self) -> int:
        written = 0
        for event in self._current_round_events():
            if event.get("type") not in {
                EventType.CRITIC_REVIEW.value,
                EventType.NETWORK_POST.value,
                EventType.FREE_DIALOGUE.value,
            }:
                continue
            importance = self._importance_score(event)
            if importance < 0.45:
                continue
            text = normalize_whitespace(str(event.get("content") or event.get("review") or ""))
            target_performer = event.get("performer") or self._detect_target_performer(text, event.get("mentions") or [])
            item = self.memory_store.add_item(
                text,
                {
                    "source_type": event.get("type"),
                    "source_author": event.get("author"),
                    "target_performer": target_performer,
                    "thread_id": event.get("thread_id"),
                },
                importance,
                self.current_round,
            )
            if item:
                written += 1

        for thread_id, events in self._threads_for_round().items():
            if len(events) < 2:
                continue
            try:
                summary = self._summarize_thread(thread_id, events)
            except Exception:
                summary = ""
            if not summary:
                continue
            target_performer = None
            for event in events:
                target_performer = event.get("performer") or target_performer
                if target_performer:
                    break
            item = self.memory_store.add_item(
                summary,
                {
                    "source_type": "thread_summary",
                    "source_author": "system",
                    "target_performer": target_performer,
                    "thread_id": thread_id,
                },
                0.7,
                self.current_round,
            )
            if item:
                written += 1
        return written

    def _save_round(self) -> None:
        round_events = self._current_round_events()
        round_data = {
            "round": self.current_round,
            "condition": self.condition,
            "topic": self.current_topic,
            "topic_description": self.current_topic_description,
            "performers": [perf["performer"] for perf in self.current_performances],
            "performance_titles": {perf["performer"]: perf.get("title", "") for perf in self.current_performances},
            "events_count": len(round_events),
            "memory_items_total": len(self.memory_store.items),
            "threads": self._threads_for_round(),
            "timestamp": datetime.now().isoformat(),
        }
        data_manager.append_round(round_data)
        agents_data = {
            "performers": [p.to_dict() for p in self.performers],
            "critics": [c.to_dict() for c in self.critics],
            "audience": [a.to_dict() for a in self.audience],
            "moderator": self.moderator.to_dict() if self.moderator else {},
        }
        data_manager.save_round_agents(self.current_round, agents_data)
        self.save_agents()
        if self.round_start_time is not None:
            data_manager.complete_round(self.current_round, time.time() - self.round_start_time)
        self.emit_event(
            Event.create_round_complete(
                self.current_round,
                self.current_topic,
                self.condition,
                len(round_events),
                len(self.memory_store.items),
            )
        )

    def get_status(self) -> Dict[str, Any]:
        return {
            "state": self.state.value,
            "condition": self.condition,
            "current_round": self.current_round,
            "current_step": self.current_step,
            "current_topic": self.current_topic,
            "total_rounds": self.total_rounds,
            "events": len(data_manager.load_events()),
            "memory_items": len(self.memory_store.items),
        }


simulation_engine = SimulationEngine()
