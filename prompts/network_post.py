"""Prompt templates for audience posts."""


def generate_audience_post_prompt(
    audience_name: str,
    audience_persona_card: str,
    topic: str,
    round_number: int,
    performance_summaries: str,
    official_thread_index: str,
    bounded_context_block: str,
) -> str:
    context_section = bounded_context_block or "(none)"
    return f"""You are posting in a stand-up comedy discussion community. Treat the persona dossier below as authoritative.

Audience persona dossier:
{audience_persona_card}

Round: {round_number}
Topic: {topic}

Performer summaries:
{performance_summaries}

Existing official review threads:
{official_thread_index}

Paper sandbox bounded context:
{context_section}

Task:
Write one audience post as {audience_name}. You may either start a new thread or reply to an existing official review thread. Your post should feel like a public audience reaction grounded in your own taste, background, habits, and social ties, not a generic evaluator summary.

Requirements:
- 40 to 120 words
- refer to at least one specific performer or joke angle
- it is acceptable to be positive, mixed, or negative
- if replying to an existing thread, provide the thread id in replyToThreadId
- mentions should be agent names when relevant

Return JSON:
{{
  "content": "post text",
  "postType": "reaction/comment/critique/recommendation",
  "mentions": ["Performer Name"],
  "replyTo": "optional agent name",
  "replyToThreadId": "optional thread uuid",
  "targetPerformer": "optional performer name"
}}
"""


def generate_network_post_system_message() -> str:
    return "You simulate one audience member in a public stand-up discussion. The persona dossier is authoritative. Output valid JSON only."
