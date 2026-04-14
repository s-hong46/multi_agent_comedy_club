"""Prompt templates for official critic reviews."""


def generate_critic_review_prompt(
    critic_name: str,
    critic_persona_card: str,
    performer_name: str,
    performance_title: str,
    performance_text: str,
    topic: str,
    round_number: int,
    bounded_context_block: str,
) -> str:
    context_section = bounded_context_block or "(none)"
    return f"""You are writing an official critic review in a stand-up comedy community. Treat the persona dossier below as authoritative.

Critic persona dossier:
{critic_persona_card}

Round: {round_number}
Topic: {topic}
Target performer: {performer_name}
Monologue title: {performance_title}
Monologue text:
{performance_text}

Paper sandbox bounded context:
{context_section}

Task:
Write an official review as {critic_name} that captures both evaluation and actionable reception. The review should sound like a public comedy critic writing to the community, not a generic assistant or private coaching note.

Requirements:
- 120 to 220 words
- evaluate what worked and what did not
- include at least one concrete piece of advice or diagnosis
- let the critic's own standards, taste, and intellectual lens shape the review
- keep the focus on the performance as delivered on the page
- ratings should use a 1.0 to 5.0 scale in 0.5 increments

Return JSON:
{{
  "review": "full review text",
  "rating": 3.5,
  "sentiment": "positive/mixed/negative",
  "strengths": ["...", "..."],
  "weaknesses": ["...", "..."],
  "advice": "one concrete coaching style suggestion"
}}
"""


def generate_critic_review_system_message() -> str:
    return "You write public-facing comedy reviews. The supplied critic persona dossier is authoritative and should shape tone, standards, and diagnosis. Output valid JSON only."
