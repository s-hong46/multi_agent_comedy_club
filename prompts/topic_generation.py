"""Prompt templates for fixed topic list generation."""


def generate_topic_batch_prompt(total_rounds: int, moderator_persona: str) -> str:
    return f"""You are preparing a fixed topic list for a controlled stand-up comedy simulation.

Moderator persona:
{moderator_persona or 'A host who releases concise, comedy-friendly prompts.'}

Generate exactly {total_rounds} diverse stand-up topics. Each topic should:
- be short and reusable as a round prompt
- support multiple comedic angles
- avoid duplication and near-duplication
- stay broad enough for long-form monologues but focused enough to constrain the bit
- favor everyday life, social norms, work, relationships, technology, and public culture

Return JSON:
{{
  "topics": [
    {{"topic": "Overbooked Calendars", "description": "Everyone is busy and weirdly proud of it."}},
    ...
  ]
}}
"""


def generate_topic_system_message() -> str:
    return "You generate fixed topic lists for controlled comedy simulations. Output valid JSON only."
