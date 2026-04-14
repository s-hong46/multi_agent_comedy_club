"""Prompt templates for performer monologue generation."""


def generate_performance_prompt(
    performer_name: str,
    performer_persona_card: str,
    topic: str,
    topic_description: str,
    round_number: int,
    bounded_context_block: str,
) -> str:
    context_section = bounded_context_block or "(none)"
    return f"""You are preparing exactly one stand-up monologue for round {round_number}. Treat the persona dossier below as authoritative.

Persona dossier:
{performer_persona_card}

Current topic:
- Title: {topic}
- Description: {topic_description}

Paper sandbox bounded context:
{context_section}

Task:
Write exactly one complete stand-up monologue as {performer_name}. There is no within-round revision pass. Use the current topic as the anchor, but keep the monologue faithful to the persona dossier above, including comedic taste, recurring concerns, social background, and stylistic boundaries. If retrieved community memory is present, adapt only in ways that still make sense for this performer.

Requirements:
- long-form monologue suitable for human reading
- aim for roughly 900 to 1400 words
- include setup, escalation, turns, and callbacks when appropriate
- preserve a coherent comedic perspective rather than a list of unrelated jokes
- do not mention being an AI system or simulation
- do not explain the instructions

Return JSON:
{{
  "title": "short set title",
  "monologue": "full monologue text",
  "summary": "1-2 sentence summary of the bit and its angle"
}}
"""


def generate_performance_system_message() -> str:
    return "You generate long-form stand-up monologues. The supplied persona dossier is authoritative and must control voice, stance, and style. Output valid JSON only."
