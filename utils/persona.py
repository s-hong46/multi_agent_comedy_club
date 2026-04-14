from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional

import config
from sandbox.protocol import EXPECTED_AUDIENCE, EXPECTED_CRITICS, EXPECTED_HOST, EXPECTED_PERFORMERS


EXPECTED_PERSONA_NAMES = EXPECTED_PERFORMERS + EXPECTED_CRITICS + EXPECTED_AUDIENCE + [EXPECTED_HOST]


@lru_cache(maxsize=1)
def load_fixed_persona_map() -> Dict[str, str]:
    """Load the fixed persona text bundled with the artifact."""

    if not config.FIXED_PERSONA_PATH.exists():
        raise FileNotFoundError(
            f"Missing fixed persona file: {config.FIXED_PERSONA_PATH}. "
            "The paper sandbox requires bundled persona text for all 35 agents."
        )

    with open(config.FIXED_PERSONA_PATH, "r", encoding="utf-8") as file:
        payload = json.load(file)

    personas = payload.get("personas", payload)
    if not isinstance(personas, dict):
        raise ValueError("Fixed persona file must contain a persona mapping.")

    normalized = {
        str(name).strip(): re.sub(r"\s+", " ", str(text)).strip()
        for name, text in personas.items()
        if str(name).strip()
    }
    missing = [name for name in EXPECTED_PERSONA_NAMES if not normalized.get(name)]
    extra = sorted(set(normalized) - set(EXPECTED_PERSONA_NAMES))
    if missing:
        raise ValueError(f"Fixed persona file is missing required agents: {missing}")
    if extra:
        raise ValueError(f"Fixed persona file contains agents outside the paper roster: {extra}")
    return {name: normalized[name] for name in EXPECTED_PERSONA_NAMES}


def apply_fixed_persona(data: Dict[str, Any]) -> Dict[str, Any]:
    """Inject bundled fixed persona text into one agent row."""

    enriched = dict(data)
    name = enriched.get("name")
    persona = load_fixed_persona_map().get(name)
    if not persona:
        raise ValueError(f"No fixed persona text found for agent: {name}")
    enriched["personaPrompt"] = persona
    return enriched


ROLE_DIRECTIVES = {
    "performer": (
        "Stay fully in character as a stand-up comedian. Your voice, comedic angle, "
        "topic selection within the prompt, and reaction to social feedback should all "
        "follow the persona dossier below."
    ),
    "critic": (
        "Stay fully in character as a public comedy critic. Your judgments should reflect "
        "your critical focus, standards, and stylistic preferences rather than generic praise."
    ),
    "audience": (
        "Stay fully in character as an audience member in this comedy community. React from "
        "your own taste, habits, social background, and relationships rather than as a neutral evaluator."
    ),
    "moderator": (
        "Stay fully in character as the host/moderator. Your role is to frame rounds and keep the "
        "controlled simulation legible without becoming the main creative voice."
    ),
}


def _bullet(values: Iterable[str]) -> str:
    cleaned = [str(value).strip() for value in values if str(value).strip()]
    return ", ".join(cleaned) if cleaned else "(none)"


def _relationship_snippets(agent_name: str, narrative: str, all_agents: List[Any]) -> List[str]:
    snippets: List[str] = []
    if not narrative:
        return snippets
    sentences = re.split(r"(?<=[.!?])\s+", narrative)
    for other in all_agents:
        other_name = getattr(other, "name", None)
        if not other_name or other_name == agent_name:
            continue
        for sentence in sentences:
            if other_name in sentence:
                normalized = re.sub(r"\s+", " ", sentence).strip()
                if normalized and normalized not in snippets:
                    snippets.append(normalized)
                break
    return snippets[:5]


def compose_persona_card(agent: Any, all_agents: Optional[List[Any]] = None) -> str:
    role = getattr(agent, "role", "unknown")
    name = getattr(agent, "name", "Unknown")
    description = getattr(agent, "description", "") or ""
    background = getattr(agent, "background", "") or ""
    narrative = getattr(agent, "persona_prompt", "") or ""
    if not narrative:
        raise ValueError(f"Agent {name} has no injected fixed persona text.")

    interests = getattr(agent, "interests", []) or []
    traits = getattr(agent, "personality_traits", []) or []
    triggers = getattr(agent, "interest_triggers", []) or []
    intolerance = getattr(agent, "intolerance_triggers", []) or []
    prefs = getattr(agent, "comedy_preferences", {}) or {}
    relationships = _relationship_snippets(name, narrative, all_agents or [])

    parts = [
        f"Identity: You are {name}. Role: {role}.",
        f"Role directive: {ROLE_DIRECTIVES.get(role, 'Stay faithful to the persona dossier below.')}",
        f"Authoritative fixed persona: {narrative}",
    ]
    if background:
        parts.append(f"Background: {background}")
    if description and description not in narrative:
        parts.append(f"Short description: {description}")

    if prefs:
        pref_lines = []
        if prefs.get("favoriteStyles"):
            pref_lines.append(f"preferred humor styles: {_bullet(prefs['favoriteStyles'])}")
        if prefs.get("dislikedStyles"):
            pref_lines.append(f"disliked humor styles: {_bullet(prefs['dislikedStyles'])}")
        if prefs.get("topicInterests"):
            pref_lines.append(f"topic interests: {_bullet(prefs['topicInterests'])}")
        if prefs.get("criticalFocus"):
            pref_lines.append(f"critical focus: {_bullet(prefs['criticalFocus'])}")
        if "sensitivityLevel" in prefs:
            pref_lines.append(f"sensitivity level: {prefs['sensitivityLevel']}/100")
        if pref_lines:
            parts.append("Comedy stance: " + "; ".join(pref_lines))

    if interests:
        parts.append(f"Interests and hobbies: {_bullet(interests)}")
    if traits:
        parts.append(f"Personality traits: {_bullet(traits)}")
    if triggers:
        parts.append(f"Likely engagement triggers: {_bullet(triggers)}")
    if intolerance:
        parts.append(f"Likely intolerance or rebuttal triggers: {_bullet(intolerance)}")
    if relationships:
        parts.append("Known social ties in the club: " + " | ".join(relationships))

    return "\n".join(parts)
